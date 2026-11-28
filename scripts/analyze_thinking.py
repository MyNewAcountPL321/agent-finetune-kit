#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Analiza ROZUMOWANIA (blok "thinking" -> "Plan:") w danych treningowych.

Pytanie, na ktore odpowiada: czy model nauczy sie GLEBOKIEGO planowania,
czy tylko "szybkiego myslenia" (1-3 zdania)?

Liczy dla kazdej tury asystenta:
  * dlugosc rozumowania w znakach (i przyblizone tokeny),
  * rozklad: ile tur ma 0 / <200 / 200-800 / 800-2000 / >2000 znakow,
  * jezyk rozumowania (PL vs EN) - heurystyka: polskie znaki diakrytyczne
    + polskie slowa funkcyjne vs angielskie,
  * czy tura ma wywolania narzedzi (planowanie przed akcja).

Zrodla: surowe sesje (--sessions-dir) albo gotowe lekcje (--lessons).

Uzycie:
  python scripts/analyze_thinking.py --sessions-dir dataset_cline/sessions_raw
  python scripts/analyze_thinking.py --lessons dataset_cline/cline_lessons.jsonl
"""

import argparse
import glob
import json
import re
import statistics as st
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # korzen repo - dziala po klonie
PL_CHARS = set("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ")
PL_WORDS = {"nie", "jest", "się", "że", "aby", "który", "oraz", "lub", "ale",
            "można", "trzeba", "należy", "sprawdzę", "sprawdzić", "muszę", "zrobić"}
EN_WORDS = {"the", "is", "and", "to", "with", "this", "that", "for", "user",
            "let", "check", "need", "will", "should", "file", "code"}
WORD_RE = re.compile(r"[a-ząćęłńóśźż]+", re.IGNORECASE)
BUCKETS = [(0, 0, "brak"), (1, 200, "<200 zn."), (201, 800, "200-800"),
           (801, 2000, "800-2000"), (2001, 10**9, ">2000")]


def lang_of(text):
    """Prosty klasyfikator PL/EN dla krotkiego rozumowania."""
    low = text.lower()
    pl_dia = sum(1 for c in text if c in PL_CHARS)
    words = set(w.lower() for w in WORD_RE.findall(low))
    pl = len(words & PL_WORDS) + min(pl_dia, 10) * 0.5
    en = len(words & EN_WORDS)
    if pl > en:
        return "PL"
    if en > pl:
        return "EN"
    return "?"


def bucket(n):
    for lo, hi, name in BUCKETS:
        if lo <= n <= hi:
            return name
    return "?"


def main():
    ap = argparse.ArgumentParser(description="Analiza rozumowania w danych")
    ap.add_argument("--sessions-dir", default=None)
    ap.add_argument("--lessons", default=None)
    ap.add_argument("--per-model", action="store_true")
    ap.add_argument("--examples", type=int, default=3,
                    help="ile najdluzszych przykladow wypisac")
    args = ap.parse_args()

    lens, langs, bcount = [], Counter(), Counter()
    with_tools = 0
    n_turns = 0
    per_model = {}
    longest = []

    def handle(text, has_tools, model="?"):
        nonlocal with_tools, n_turns
        n_turns += 1
        n = len(text or "")
        lens.append(n)
        bcount[bucket(n)] += 1
        if has_tools:
            with_tools += 1
        if text:
            lg = lang_of(text)
            langs[lg] += 1
            m = per_model.setdefault(model, {"n": 0, "chars": 0, "PL": 0, "EN": 0})
            m["n"] += 1
            m["chars"] += n
            m[lg] = m.get(lg, 0) + 1
            longest.append((n, model, text[:160].replace("\n", " ")))

    if args.lessons:
        for line in open(args.lessons, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            mod = (r.get("meta") or {}).get("model_dominant", "?")
            for m in r["messages"]:
                if m.get("role") != "assistant":
                    continue
                txt = m.get("content") or ""
                if m.get("reasoning_content"):
                    txt = m["reasoning_content"] + "\n" + txt
                handle(txt, bool(m.get("tool_calls")), mod)
    else:
        d = args.sessions_dir or str(ROOT / "dataset_cline/sessions_raw")
        for fp in sorted(glob.glob(str(Path(d) / "*" / "*.messages.json"))):
            try:
                sess = json.load(open(fp, encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            for m in sess.get("messages") or []:
                if m.get("role") != "assistant":
                    continue
                blocks = [b for b in (m.get("content") or []) if isinstance(b, dict)]
                txt = "\n".join(b.get("thinking", "") for b in blocks
                                if b.get("type") == "thinking")
                info = m.get("modelInfo") or {}
                mod = (info.get("id") if isinstance(info, dict) else None) or "?"
                handle(txt, any(b.get("type") == "tool_use" for b in blocks), mod)

    n = len(lens) or 1
    print(f"tur asystenta: {n_turns}")
    print(f"  z rozumowaniem: {sum(1 for x in lens if x)} ({100*sum(1 for x in lens if x)/n:.0f}%)")
    print(f"  z wywolaniem narzedzia: {with_tools} ({100*with_tools/n:.0f}%)")
    print(f"  srednia dlugosc rozumowania: {st.mean(lens):.0f} znakow "
          f"(mediana {st.median(lens):.0f}, max {max(lens)})")
    print(f"  ~tokeny (znaki/3): srednio {st.mean(lens)/3:.0f}")
    print("\nrozklad dlugosci:")
    for _, _, name in BUCKETS:
        c = bcount.get(name, 0)
        print(f"  {name:>10}: {c:6}  ({100*c/n:4.1f}%)")
    print("\njezyk rozumowania:")
    tot_l = sum(langs.values()) or 1
    for k, v in langs.most_common():
        print(f"  {k}: {v:6}  ({100*v/tot_l:4.1f}%)")
    if args.per_model:
        print("\nper model (srednia dlugosc / jezyk):")
        for mod, m in sorted(per_model.items(), key=lambda kv: -kv[1]["n"])[:20]:
            print(f"  {mod[:44]:44} n={m['n']:6} sr={m['chars']/max(1,m['n']):6.0f} "
                  f"PL={m.get('PL',0):6} EN={m.get('EN',0):6}")
    if args.examples:
        print(f"\n{args.examples} najdluzszych przykladow rozumowania:")
        for nn, mod, ex in sorted(longest, reverse=True)[: args.examples]:
            print(f"  [{nn} zn.] {mod}: {ex}...")


if __name__ == "__main__":
    main()
