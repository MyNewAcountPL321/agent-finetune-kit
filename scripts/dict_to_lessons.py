#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Konwerter PRAWDZIWYCH slownikow/korpusow PL<->EN na lekcje treningowe.

Zrodla (pobierane osobno, patrz sekcja "POBIERANIE" nizej):
  * OPUS-Tatoeba  - 55 930 par zdan EN<->PL (krotkie, naturalne zdania)
      https://object.pouta.csc.fi/OPUS-Tatoeba/v2023-04-12/moses/en-pl.txt.zip
      -> data_pl/Tatoeba.en-pl.en + Tatoeba.en-pl.pl (linia do linii)
  * kaikki.org (Wiktionary) - slowa polskie z angielskimi odpowiednikami
      https://kaikki.org/dictionary/Polish/kaikki.org-dictionary-Polish.jsonl
      (897 MB - pobieramy WYCINEK, np. curl -r 0-125000000)
  * pl-ds-dict - angielsko-polski slownik Data Science (EN->PL)
      https://github.com/pl-ds-dict/pl-ds-dict.github.com (branch source,
      content/dict_entries/*.md, pole recommended_translation)

Wynik: JSONL {"messages":[user,assistant]} -> do buildera jako --polish.

Uzycie:
  /home/user/ai/venv/bin/python scripts/dict_to_lessons.py \
      --tatoeba-dir data_pl --kaikki data_pl/kaikki_pl_part.jsonl \
      --ds-dir data_pl/pl-ds-dict --out dataset_cline/pl_dict.jsonl --stats
"""

import argparse
import glob
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # korzen repo - dziala po klonie
MIN_LEN, MAX_LEN = 4, 140
BAD = re.compile(r"http|www\.|@|\.com", re.IGNORECASE)
PL_CHARS = set("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ")


def lesson(user, assistant, src):
    return {"messages": [{"role": "user", "content": user},
                         {"role": "assistant", "content": assistant}],
            "meta": {"source": src}}


def looks_english(text):
    """Prosty test: brak polskich znakow + brak typowo polskich slow."""
    if any(c in PL_CHARS for c in text):
        return False
    low = text.lower()
    return not any(w in low.split() for w in ("się", "jest", "nie", "oraz", "który"))


def from_tatoeba(dirpath, limit, rows):
    en_f = Path(dirpath) / "Tatoeba.en-pl.en"
    pl_f = Path(dirpath) / "Tatoeba.en-pl.pl"
    if not (en_f.exists() and pl_f.exists()):
        print(f"[tatoeba] brak plikow w {dirpath} - pomijam")
        return 0
    seen, n = set(), 0
    with open(en_f, encoding="utf-8") as fe, open(pl_f, encoding="utf-8") as fp:
        for en, pl in zip(fe, fp):
            en, pl = en.strip(), pl.strip()
            if not (MIN_LEN <= len(en) <= MAX_LEN and MIN_LEN <= len(pl) <= MAX_LEN):
                continue
            if BAD.search(en) or BAD.search(pl) or en.lower() == pl.lower():
                continue
            key = (en, pl)
            if key in seen:
                continue
            seen.add(key)
            rows.append(lesson(f"Przetłumacz na polski: {en}", pl, "tatoeba"))
            rows.append(lesson(f"Przetłumacz na angielski: {pl}", en, "tatoeba"))
            n += 1
            if limit and n >= limit:
                break
    return n


def from_kaikki(path, limit, rows):
    if not path or not Path(path).exists():
        print(f"[kaikki] brak {path} - pomijam")
        return 0
    n, bad = 0, 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except json.JSONDecodeError:
                bad += 1
                continue
            word = (o.get("word") or "").strip()
            # bierzemy tylko sensowne hasla: alfabetyczne, nie za dlugie
            if not word or len(word) > 24 or not re.match(r"^[\wąćęłńóśźżĄĆĘŁŃÓŚŹŻ \-]+$", word):
                continue
            gloss = None
            for s in o.get("senses") or []:
                for g in s.get("glosses") or []:
                    g = g.strip()
                    if 2 <= len(g) <= 60 and looks_english(g):
                        gloss = g
                        break
                if gloss:
                    break
            if not gloss:
                continue
            rows.append(lesson(f"Przetłumacz na angielski: {word}", gloss, "kaikki"))
            rows.append(lesson(f"Co znaczy po polsku: {gloss}", word, "kaikki"))
            n += 1
            if limit and n >= limit:
                break
    print(f"[kaikki] wpisow: {n} (uszkodzone linie: {bad})")
    return n


def from_ds_dict(dirpath, rows):
    if not dirpath or not Path(dirpath).exists():
        print(f"[pl-ds-dict] brak {dirpath} - pomijam")
        return 0
    n = 0
    for fp in sorted(glob.glob(str(Path(dirpath) / "*.md"))):
        txt = Path(fp).read_text(encoding="utf-8", errors="replace")
        m = re.search(r"^---\s*(.*?)\s*---", txt, re.DOTALL | re.MULTILINE)
        if not m:
            continue
        head = m.group(1)
        title = re.search(r'title:\s*"?(.*?)"?\s*$', head, re.MULTILINE)
        rec = re.search(r'recommended_translation:\s*"?(.*?)"?\s*$', head, re.MULTILINE)
        if not (title and rec):
            continue
        en, pl = title.group(1).strip(), rec.group(1).strip()
        rows.append(lesson(f"Przetłumacz na polski (Data Science): {en}", pl, "pl-ds-dict"))
        rows.append(lesson(f"Jak po angielsku powiesz: {pl}?", en, "pl-ds-dict"))
        n += 1
    return n


def main():
    ap = argparse.ArgumentParser(description="Slowniki PL<->EN -> lekcje treningowe")
    ap.add_argument("--tatoeba-dir", default=str(ROOT / "data_pl"))
    ap.add_argument("--tatoeba-limit", type=int, default=6000,
                    help="ile PAR zdan z Tatoeba (x2 lekcje); 0 = wszystkie 55930")
    ap.add_argument("--kaikki", default=str(ROOT / "data_pl/kaikki_pl_part.jsonl"))
    ap.add_argument("--kaikki-limit", type=int, default=20000)
    ap.add_argument("--ds-dir", default=str(ROOT / "data_pl/pl-ds-dict/content/dict_entries"))
    ap.add_argument("--out", default=str(ROOT / "dataset_cline/pl_dict.jsonl"))
    ap.add_argument("--seed", type=int, default=3407)
    ap.add_argument("--stats", action="store_true")
    args = ap.parse_args()

    random.seed(args.seed)
    rows = []
    n_tat = from_tatoeba(args.tatoeba_dir, args.tatoeba_limit, rows)
    n_kai = from_kaikki(args.kaikki, args.kaikki_limit, rows)
    n_ds = from_ds_dict(args.ds_dir, rows)

    random.shuffle(rows)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"\ntatoeba : {n_tat} par zdan")
    print(f"kaikki  : {n_kai} hasel")
    print(f"pl-ds   : {n_ds} terminow")
    print(f"lekcji  : {len(rows)}  -> {args.out}")
    if args.stats:
        src = {}
        for r in rows:
            s = r["meta"]["source"]
            src[s] = src.get(s, 0) + 1
        print("zrodla:", src)


if __name__ == "__main__":
    main()
