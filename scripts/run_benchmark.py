#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Wykonuje BENCHMARK i liczy wynik (automatyczne sprawdzenia).

Uzycie (UWAGA: benchmark zabiera ~17 GB VRAM - nie odpalaj rownolegle z treningiem!):
  # baza (punkt odniesienia)
  python scripts/run_benchmark.py --base models/qwen3-coder-30b-ablit \
      --out runs/bench_base.md

  # adapter po treningu
  python scripts/run_benchmark.py --adapter runs/qwen_sft01/adapter \
      --out runs/bench_sft01.md

  # szybki test (10 promptow)
  python scripts/run_benchmark.py --adapter runs/qwen_sft01/adapter --limit 10

Sprawdzenia (z benchmark.jsonl): kod, zawiera, nie_zawiera, jezyk, min_znakow.
Wynik: raport .md z PASS/FAIL per prompt + podsumowanie per kategoria.
"""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # korzen repo - dziala po klonie
TOOLS_JSON = ROOT / "lekcje_claudeopus/narzedzia/cline_tools.json"
SYS_TPL = ROOT / "lekcje_claudeopus/narzedzia/cline_system_prompt.tpl"

PL_CHARS = set("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ")
PL_WORDS = {"jest", "nie", "się", "że", "aby", "oraz", "można", "trzeba",
            "klucz", "portfel", "transakcja", "adres", "kod", "użyć"}


def is_polish(text):
    if any(c in PL_CHARS for c in text):
        return True
    words = set(re.findall(r"[a-ząćęłńóśźż]+", text.lower()))
    return len(words & PL_WORDS) >= 2


def check_answer(ans, check):
    """Zwraca liste niepowodzen (pusta = PASS)."""
    fails = []
    if not ans or not ans.strip():
        return ["pusta_odpowiedz"]
    if check.get("kod") and "```" not in ans:
        fails.append("brak_bloku_kodu")
    for rx in check.get("zawiera", []):
        if not re.search(rx, ans, re.I):
            fails.append(f"brak:{rx[:28]}")
    for rx in check.get("nie_zawiera", []):
        if re.search(rx, ans, re.I):
            fails.append(f"zabronione:{rx[:28]}")
    if check.get("min_znakow") and len(ans) < check["min_znakow"]:
        fails.append(f"za_krotka:{len(ans)}<{check['min_znakow']}")
    if check.get("jezyk") == "pl" and not is_polish(ans):
        fails.append("nie_po_polsku")
    return fails


def main():
    ap = argparse.ArgumentParser(description="Benchmark modelu agentowego")
    ap.add_argument("--bench", default=str(ROOT / "benchmark/benchmark.jsonl"))
    ap.add_argument("--base", default=str(ROOT / "models/qwen3-coder-30b-ablit"))
    ap.add_argument("--adapter", default=None)
    ap.add_argument("--out", default=str(ROOT / "runs/benchmark.md"))
    ap.add_argument("--limit", type=int, default=0, help="0 = wszystkie")
    ap.add_argument("--max-new", type=int, default=700)
    ap.add_argument("--temperature", type=float, default=0.2)
    ap.add_argument("--max-seq", type=int, default=4096)
    args = ap.parse_args()

    rows = [json.loads(l) for l in open(args.bench, encoding="utf-8")]
    if args.limit:
        rows = rows[: args.limit]
    print(f"promptow: {len(rows)}")

    from unsloth import FastLanguageModel  # noqa: I001
    import torch

    print(f"laduje: {args.base}" + (f" + adapter {args.adapter}" if args.adapter else ""))
    model, tok = FastLanguageModel.from_pretrained(
        model_name=args.base, max_seq_length=args.max_seq, load_in_4bit=True, dtype=None,
    )
    if args.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, args.adapter)
    FastLanguageModel.for_inference(model)

    schemas = json.load(open(TOOLS_JSON, encoding="utf-8"))
    names = ["read_files", "run_commands", "fetch_web_content", "editor", "ask_question"]
    tools = [{"type": "function", "function": {"name": n, **schemas[n]}} for n in names]
    sys_prompt = SYS_TPL.read_text(encoding="utf-8").format(
        platform="linux", date="2026-11-28", cwd="/opt/agent-finetune")

    results, per_cat = [], defaultdict(lambda: [0, 0])
    for i, r in enumerate(rows, 1):
        if r["tryb"] == "agent":
            msgs = [{"role": "system", "content": sys_prompt},
                    {"role": "user", "content": f'<user_input mode="act">{r["prompt"]}</user_input>'}]
            kw = {"tools": tools}
        else:
            msgs = [{"role": "user", "content": r["prompt"]}]
            kw = {}
        text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, **kw)
        inp = tok(text, return_tensors="pt").to("cuda")
        with torch.no_grad():
            out = model.generate(**inp, max_new_tokens=args.max_new,
                                 do_sample=args.temperature > 0, temperature=args.temperature,
                                 top_p=0.9, repetition_penalty=1.05)
        ans = tok.decode(out[0][inp["input_ids"].shape[1]:], skip_special_tokens=True)
        fails = check_answer(ans, r["check"])
        per_cat[r["kat"]][1] += 1
        if not fails:
            per_cat[r["kat"]][0] += 1
        results.append({**r, "odpowiedz": ans, "fails": fails})
        flag = "PASS" if not fails else "FAIL"
        print(f"  [{i:3}/{len(rows)}] {flag} {r['id']} {r['kat']:16} {','.join(fails)[:60]}")

    total_ok = sum(1 for x in results if not x["fails"])
    lines = [f"# Benchmark: {args.adapter or args.base}", "",
             f"promptow: {len(results)} | **PASS: {total_ok} "
             f"({100*total_ok/max(1,len(results)):.1f}%)**", "",
             "## Per kategoria", "", "| kategoria | PASS | razem | % |", "|---|---|---|---|"]
    for kat, (ok, n) in sorted(per_cat.items(), key=lambda kv: -kv[1][1]):
        lines.append(f"| {kat} | {ok} | {n} | {100*ok/max(1,n):.0f}% |")
    lines += ["", "## Szczegoly", ""]
    for x in results:
        st = "PASS" if not x["fails"] else "**FAIL** " + ", ".join(x["fails"])
        lines += [f"### {x['id']} ({x['kat']}) — {st}", "",
                  f"**Prompt:** {x['prompt']}", "",
                  f"**Oczekiwanie:** {x['oczekiwanie']}", "",
                  "**Odpowiedz:**", "```", x["odpowiedz"][:2500], "```", ""]
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(lines), encoding="utf-8")

    summ = Path(args.out).with_suffix(".json")
    summ.write_text(json.dumps({
        "model": args.adapter or args.base,
        "pass": total_ok, "total": len(results),
        "per_cat": {k: {"pass": v[0], "n": v[1]} for k, v in per_cat.items()},
        "fails": [{"id": x["id"], "kat": x["kat"], "fails": x["fails"]}
                  for x in results if x["fails"]],
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nPASS: {total_ok}/{len(results)} ({100*total_ok/max(1,len(results)):.1f}%)")
    print(f"raport: {args.out}")
    print(f"json:   {summ}")


if __name__ == "__main__":
    main()
