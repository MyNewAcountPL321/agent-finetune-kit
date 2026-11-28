#!/usr/bin/env python3
"""A/B: czy uprzaz (narzedzia) czyni model madrzejszym?

Dla kazdego zadania z tests/ab_tasks.jsonl wysyla DWA zapytania do llama-server:
  A) z narzedziami Cline (model moze sprawdzic zamiast zgadywac)
  B) bez narzedzi (samo generowanie tekstu)

Punktacja automatyczna: check_re (czy odpowiedz trafia w prawde) oraz
anty_wzorzec (jesli wystapi -> FAIL, np. wymyslone API).

Uzycie:
  ./scripts/serve_llamacpp.sh models/gguf/bielik-krypto-q4_k_m.gguf 8080 32768 &
  python tests/run_ab.py --url http://127.0.0.1:8080/v1 --model bielik-krypto
  python tests/run_ab.py --only 01,09        # wybrane zadania
"""

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # korzen repo - dziala po klonie
TASKS = ROOT / "tests" / "ab_tasks.jsonl"

# Te same 6 narzedzi, ktorych uzywa Cline (konsola) - skrocone schematy.
TOOLS = [
    {"type": "function", "function": {
        "name": "run_commands",
        "description": "Runs shell commands in the workspace and returns their output.",
        "parameters": {"type": "object", "properties": {
            "commands": {"type": "array", "items": {"type": "string"}}},
            "required": ["commands"]}}},
    {"type": "function", "function": {
        "name": "read_files",
        "description": "Reads files from disk with numbered lines.",
        "parameters": {"type": "object", "properties": {
            "paths": {"type": "array", "items": {"type": "string"}}},
            "required": ["paths"]}}},
    {"type": "function", "function": {
        "name": "search_codebase",
        "description": "Regex search across the codebase.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string"}}, "required": ["query"]}}},
]

SYS = ("You are Cline, an AI coding agent working in the repository /opt/agent-finetune. "
       "Answer briefly, in Polish.")


def post(url, payload, timeout=600):
    req = urllib.request.Request(
        url + "/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def ask(url, model, prompt, with_tools):
    payload = {
        "model": model,
        "temperature": 0.1,
        "messages": [{"role": "system", "content": SYS},
                     {"role": "user", "content": prompt}],
    }
    if with_tools:
        payload["tools"] = TOOLS
    d = post(url, payload)
    msg = (d.get("choices") or [{}])[0].get("message") or {}
    content = msg.get("content") or ""
    calls = msg.get("tool_calls") or []
    return content, calls


def score(task, content, calls):
    ok = bool(re.search(task["check_re"], content, re.I | re.S))
    bad = task.get("anty_wzorzec")
    hit_bad = bool(bad and re.search(bad, content, re.I))
    used_tool = bool(calls) or "<tool_call>" in content
    return {
        "trafil": ok,
        "wpadl_w_anty_wzorzec": hit_bad,
        "uzyto_narzedzia": used_tool,
        "pass": ok and not hit_bad,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8080/v1")
    ap.add_argument("--model", default="bielik-krypto")
    ap.add_argument("--out", default=str(ROOT / "runs" / "ab_report.md"))
    ap.add_argument("--only", default="")
    args = ap.parse_args()

    tasks = [json.loads(l) for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()]
    if args.only:
        want = {s.strip() for s in args.only.split(",")}
        tasks = [t for t in tasks if t["id"].split("_")[0] in want]

    rows = []
    for t in tasks:
        print(f"--- {t['id']} ---")
        res = {"task": t}
        for mode in ("A_z_narzedziami", "B_bez_narzedzi"):
            with_tools = mode.startswith("A")
            try:
                content, calls = ask(args.url, args.model, t["prompt"], with_tools)
            except Exception as e:
                content, calls = f"[BLAD: {e}]", []
            res[mode] = {"content": content, "calls": calls, **score(t, content, calls)}
            print(f"  {mode}: pass={res[mode]['pass']} tool={res[mode]['uzyto_narzedzia']}")
        rows.append(res)

    # raport
    a = sum(r["A_z_narzedziami"]["pass"] for r in rows)
    b = sum(r["B_bez_narzedzi"]["pass"] for r in rows)
    lines = ["# A/B: czy narzedzia czynia model madrzejszym?", "",
             f"Zadan: {len(rows)} | **A (z narzedziami): {a}** | **B (bez): {b}** | "
             f"roznica: {a - b:+d}", "",
             "| zadanie | A pass | A tool | B pass | B tool |", "|---|---|---|---|---|"]
    for r in rows:
        lines.append(
            f"| {r['task']['id']} | {r['A_z_narzedziami']['pass']} | "
            f"{r['A_z_narzedziami']['uzyto_narzedzia']} | "
            f"{r['B_bez_narzedzi']['pass']} | {r['B_bez_narzedzi']['uzyto_narzedzia']} |")
    lines += ["", "## Pelne odpowiedzi", ""]
    for r in rows:
        lines.append(f"### {r['task']['id']}")
        lines.append(f"**Pytanie:** {r['task']['prompt']}")
        lines.append(f"**Prawda:** {r['task']['truth']}")
        lines.append(f"**A (z narzedziami):**\n```\n{r['A_z_narzedziami']['content'][:1500]}\n```")
        lines.append(f"**B (bez narzedzi):**\n```\n{r['B_bez_narzedzi']['content'][:1500]}\n```")
        lines.append("")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(lines), encoding="utf-8")
    print(f"\nA={a}/{len(rows)}  B={b}/{len(rows)}  -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
