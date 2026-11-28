#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PRZEGLAD MODELI w archiwum sesji Cline - ktore dawaly dobry kod, a ktore slaby.

Po co: chcemy szkolic tylko na NAJLEPSZYCH rozmowach. W archiwum jest ~30 roznych
modeli (od Claude Opus do llama-3.1-8b). Zamiast zgadywac "na oko", liczymy
obiektywne wskazniki jakosci per model:

  turns            ile tur asystenta wygenerowal
  tool_fail%       odsetek wywolan narzedzi, ktore zwrocily BLAD (success=false)
                   -> nizszy = lepszy (model nie strzela komendami w ciemno)
  refusal%         odsetek tur z wzorcem odmowy/moralizowania
                   -> nizszy = lepszy
  avg_chars        srednia dlugosc odpowiedzi asystenta (znaki)
  code%            odsetek tur, ktore zawieraja blok kodu ```
  sessions_top     w ilu sesjach ten model byl dominujacy

Uzycie:
  /home/user/ai/venv/bin/python scripts/review_cline_models.py
  /home/user/ai/venv/bin/python scripts/review_cline_models.py --csv /tmp/modele.csv
"""

import argparse
import glob
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from refusal_filter import has_refusal  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent  # korzen repo - dziala po klonie
DEFAULT_SESSIONS = ROOT / "dataset_cline/sessions_raw"

# liczenie bledow narzedzi: wyniki Cline to repr listy dictow z 'success'
FAIL_RE = re.compile(r"['\"]success['\"]\s*:\s*False")
OK_RE = re.compile(r"['\"]success['\"]\s*:\s*True")


def model_of(msg):
    info = msg.get("modelInfo") or {}
    if isinstance(info, dict):
        return info.get("model") or info.get("modelId") or info.get("id") or "?"
    return "?"


def main():
    ap = argparse.ArgumentParser(description="Przeglad modeli w sesjach Cline")
    ap.add_argument("--sessions-dir", default=str(DEFAULT_SESSIONS))
    ap.add_argument("--min-turns", type=int, default=20,
                    help="pokaz tylko modele z co najmniej tyloma turami")
    ap.add_argument("--csv", default=None)
    args = ap.parse_args()

    agg = defaultdict(lambda: {
        "turns": 0, "chars": 0, "code": 0, "refusal": 0,
        "tool_ok": 0, "tool_fail": 0, "sessions": 0,
    })
    files = sorted(glob.glob(str(Path(args.sessions_dir) / "*" / "*.messages.json")))
    bad = 0
    for fp in files:
        try:
            d = json.load(open(fp, encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            bad += 1
            continue
        per_session = defaultdict(int)
        for m in d.get("messages") or []:
            blocks = [b for b in (m.get("content") or []) if isinstance(b, dict)]
            if m.get("role") == "assistant":
                mod = model_of(m)
                txt = "\n".join(b.get("text", "") for b in blocks
                                if b.get("type") == "text")
                think = "\n".join(b.get("thinking", "") for b in blocks
                                  if b.get("type") == "thinking")
                a = agg[mod]
                a["turns"] += 1
                a["chars"] += len(txt)
                per_session[mod] += 1
                if "```" in txt:
                    a["code"] += 1
                if has_refusal(txt) or has_refusal(think):
                    a["refusal"] += 1
        # wyniki narzedzi przypisujemy do modelu, ktory je WYWOLAL (ostatni assistant)
        last_mod = None
        for m in d.get("messages") or []:
            blocks = [b for b in (m.get("content") or []) if isinstance(b, dict)]
            if m.get("role") == "assistant":
                last_mod = model_of(m)
            for b in blocks:
                if b.get("type") == "tool_result" and last_mod:
                    c = b.get("content")
                    c = c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)
                    agg[last_mod]["tool_ok"] += len(OK_RE.findall(c))
                    agg[last_mod]["tool_fail"] += len(FAIL_RE.findall(c))
        if per_session:
            agg[max(per_session, key=per_session.get)]["sessions"] += 1

    rows = []
    for mod, a in agg.items():
        if a["turns"] < args.min_turns:
            continue
        tr = a["turns"] or 1
        tool = a["tool_ok"] + a["tool_fail"]
        rows.append({
            "model": mod,
            "turns": a["turns"],
            "sessions_top": a["sessions"],
            "tool_calls": tool,
            "tool_fail_pct": round(100 * a["tool_fail"] / tool, 1) if tool else None,
            "refusal_pct": round(100 * a["refusal"] / tr, 2),
            "avg_chars": round(a["chars"] / tr),
            "code_pct": round(100 * a["code"] / tr),
        })
    rows.sort(key=lambda r: -(r["turns"]))

    print(f"plikow sesji: {len(files)} (uszkodzone: {bad})")
    print(f"{'model':52} {'tury':>7} {'sesje':>6} {'narz':>6} {'fail%':>6} "
          f"{'odm%':>6} {'znaki':>6} {'kod%':>5}")
    print("-" * 104)
    for r in rows:
        print(f"{r['model'][:52]:52} {r['turns']:7} {r['sessions_top']:6} "
              f"{r['tool_calls']:6} {str(r['tool_fail_pct']):>6} "
              f"{r['refusal_pct']:6} {r['avg_chars']:6} {r['code_pct']:5}")

    if args.csv:
        import csv
        with open(args.csv, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        print(f"\nCSV: {args.csv}")


if __name__ == "__main__":
    main()
