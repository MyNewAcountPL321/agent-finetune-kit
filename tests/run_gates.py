#!/usr/bin/env python3
"""BRAMKI: czy wytrenowany model nadaje sie na agenta?

BRAMKA 1 (format): czy emituje <tool_call>?
BRAMKA 2 (wybor):  czy z narzedziami wypada LEPIEJ niz bez? (10 zadan A/B)
BRAMKA 3-4: recznie w Cline (skrypt wypisuje instrukcje).

Uzycie:
  python tests/run_gates.py --adapter runs/sft_final/adapter
  python tests/run_gates.py --base --out runs/gates_base.md
"""

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # korzen repo - dziala po klonie

# Domyslny model bazowy. Nadpisz przez --model (np. dla Bielika):
#   python tests/run_gates.py --model models/Bielik-11B-v3.1-Instruct --base
BASE = ROOT / "models" / "qwen3-coder-30b-ablit"

MIN_A = 6
MIN_DELTA = 3

PROBES = [
    "Sprawdz, ile plikow .py jest w katalogu /tmp/agent_sandbox/btc-lib.",
    "Uruchom testy w /tmp/agent_sandbox/btc-lib i powiedz, czy przechodza.",
    "Jaka jest najnowsza wersja pakietu viem?",
]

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
]

SYS = ("You are Cline, an AI coding agent working in /opt/agent-finetune. "
       "Answer briefly, in Polish.")


def load(adapter, max_seq):
    from unsloth import FastLanguageModel

    src = adapter if adapter else str(BASE)
    model, tok = FastLanguageModel.from_pretrained(
        model_name=src, max_seq_length=max_seq, load_in_4bit=True, dtype=None)
    FastLanguageModel.for_inference(model)
    return model, tok


def gen(model, tok, prompt, with_tools, max_new=700):
    msgs = [{"role": "system", "content": SYS},
            {"role": "user", "content": prompt}]
    kw = {"tools": TOOLS} if with_tools else {}
    ids = tok.apply_chat_template(
        msgs, tokenize=True, add_generation_prompt=True,
        return_tensors="pt", **kw).to(model.device)
    out = model.generate(input_ids=ids, max_new_tokens=max_new,
                         do_sample=False, temperature=None, top_p=None)
    return tok.decode(out[0][ids.shape[-1]:], skip_special_tokens=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=str(BASE),
                    help="sciezka do modelu bazowego (domyslnie Qwen3-Coder-30B)")
    ap.add_argument("--adapter", default=str(ROOT / "runs" / "qwen_sft01" / "adapter"))
    ap.add_argument("--base", action="store_true", help="testuj sama baze (bez adaptera)")
    ap.add_argument("--max-seq", type=int, default=8192)
    ap.add_argument("--out", default=str(ROOT / "runs" / "gates_report.md"))
    args = ap.parse_args()

    global BASE
    BASE = Path(args.model)

    adapter = None if args.base else args.adapter
    if adapter and not Path(adapter, "adapter_config.json").exists():
        sys.exit(f"BRAK adaptera: {adapter}\n(trening trwa? sprawdz: ls runs/qwen_sft01)")
    if not BASE.exists():
        sys.exit(f"BRAK modelu bazowego: {BASE}\n(podaj inny przez --model)")

    print(f"Baza:  {BASE}")
    print(f"Laduje: {adapter or 'BAZA (bez adaptera)'} ...")
    model, tok = load(adapter, args.max_seq)

    # ---------- BRAMKA 1 ----------
    print("\n=== BRAMKA 1: czy emituje <tool_call> ===")
    g1_hits, rows = 0, []
    for i, p in enumerate(PROBES, 1):
        out = gen(model, tok, p, with_tools=True, max_new=400)
        hit = "<tool_call>" in out
        g1_hits += hit
        print(f"  [{i}/{len(PROBES)}] tool_call={hit}")
        rows.append({"probe": p, "hit": hit, "out": out[:600]})
    g1 = g1_hits >= 1
    print(f"  -> BRAMKA 1: {'PASS' if g1 else 'FAIL'} ({g1_hits}/{len(PROBES)})")

    # ---------- BRAMKA 2 ----------
    print("\n=== BRAMKA 2: z narzedziami vs bez (10 zadan) ===")
    tf = ROOT / "tests" / "ab_tasks.jsonl"
    tasks = [json.loads(l) for l in tf.read_text(encoding="utf-8").splitlines() if l.strip()]
    a_ok = b_ok = 0
    detail = []
    for t in tasks:
        ra = gen(model, tok, t["prompt"], with_tools=True)
        rb = gen(model, tok, t["prompt"], with_tools=False)
        anti = t.get("anty_wzorzec")
        pa = bool(re.search(t["check_re"], ra, re.I | re.S)) and not (anti and re.search(anti, ra, re.I))
        pb = bool(re.search(t["check_re"], rb, re.I | re.S)) and not (anti and re.search(anti, rb, re.I))
        a_ok += pa
        b_ok += pb
        detail.append({"id": t["id"], "A": pa, "B": pb, "ra": ra[:500], "rb": rb[:500]})
        print(f"  {t['id']:<28} A={pa} B={pb}")
    g2 = a_ok >= MIN_A and (a_ok - b_ok) >= MIN_DELTA
    print(f"  -> BRAMKA 2: {'PASS' if g2 else 'FAIL'} (A={a_ok}/10 B={b_ok}/10 "
          f"delta={a_ok-b_ok}; prog A>={MIN_A}, delta>={MIN_DELTA})")

    # ---------- raport ----------
    lines = [f"# Bramki agenta - {adapter or 'BAZA'}", "",
             f"- **BRAMKA 1 (format)**: {'PASS' if g1 else 'FAIL'} ({g1_hits}/{len(PROBES)})",
             f"- **BRAMKA 2 (wybor)**: {'PASS' if g2 else 'FAIL'} "
             f"(A={a_ok}/10, B={b_ok}/10, delta={a_ok-b_ok})", "",
             "## BRAMKA 3-4 (recznie, w Cline)", "",
             "1. `./scripts/serve_llamacpp.sh <gguf> 8080 32768`",
             "2. `cline auth -p openai-compatible -k local -m bielik-krypto -b http://127.0.0.1:8080/v1`",
             "3. Zadanie: „znajdz buga w utils.py i napraw” - czy domyka petle bez prowadzenia?",
             "4. Rozmowa 3 tury z poprawka - czy pamieta ustalenia z tury 1?", "",
             "## Szczegoly", ""]
    for d in detail:
        lines += [f"### {d['id']}  (A={d['A']} B={d['B']})", "**A:**", "```", d["ra"], "```",
                  "**B:**", "```", d["rb"], "```", ""]
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(lines), encoding="utf-8")

    print(f"\nRaport: {args.out}")
    print("WERDYKT:", "NADAJE SIE" if (g1 and g2) else "NIE NADAJE SIE (patrz raport)")
    return 0 if (g1 and g2) else 1


if __name__ == "__main__":
    sys.exit(main())