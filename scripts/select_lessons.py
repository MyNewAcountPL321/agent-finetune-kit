#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""select_lessons.py -- wybiera N NAJWARTOSCIOWSZYCH lekcji z zebranych zrodel
i zapisuje train/eval/rejects. Priorytet = wartosc dla "mistrza krypto-kodu".

Kolejnosc (najpierw najcenniejsze):
  1. lekcje z PACZEK (prawdziwy kod bibliotek: bitcoinjs, ethers, viem, ccxt...) - WSZYSTKIE
  2. audyty z chain-of-thought (samscrack)   -- najwyzsza wartosc rozumowania
  3. Solidity SFT (braindao)                 -- kod kontraktow
  4. matematyka (MathInstruct)               -- wsparcie liczenia
  5. ogolny polski (alpaca)                  -- zeby nie zapomnial jezyka (malo)

Uzycie:
  python scripts/select_lessons.py --total 10000 \
      --out data/train.jsonl --eval-out data/eval.jsonl --rejects data/rejects.jsonl
"""
import argparse
import glob
import hashlib
import json
import random
import re
from pathlib import Path

# (glob, udzial w budzecie, czy wymagac szkiletu)
SOURCES = [
    ("teacher_out/006_packets_*.jsonl", 0.00, True),   # wszystkie (0 = bez limitu)
    ("teacher_out/008_ds_solidity.jsonl", 0.45, True),  # KOD w odpowiedzi (Solidity)
    ("teacher_out/007_ds_audit_cot.jsonl", 0.32, True), # rozumowanie audytu (tekst)
    ("extra/math.jsonl", 0.11, False),
    ("extra/general_pl.jsonl", 0.12, False),
]
# UWAGA: audyty (007) to TEKST - kontrakt jest w pytaniu, odpowiedz nie ma kodu.
# Sam pomiar: 320/400 losowych lekcji NIE MIALO bloku kodu w odpowiedzi (80%!).
# Dlatego wieksza waga na 008 (kod) i paczki. Jesli chcesz jeszcze wiecej kodu,
# podnies 008 do 0.6 i zmniejsz 007.
# kazdy element = jedna wymagana sekcja + jej warianty (z/bez polskich znakow)
SKEL_GROUPS = [
    ["## zrozumienie"],
    ["## plan"],
    ["## rozwiazanie", "## rozwiązanie"],
    ["## weryfikacja"],
    ["## pulapki", "## pułapki"],
]


def norm(s):
    return re.sub(r"[^a-z0-9ąćęłńóśźż]+", " ", s.lower()).strip()


def has_skeleton(t):
    lo = t.lower()
    return all(any(a in lo for a in g) for g in SKEL_GROUPS)


def load(path):
    out = []
    for ln in open(path, encoding="utf-8", errors="replace"):
        ln = ln.strip()
        if not ln:
            continue
        try:
            o = json.loads(ln)
        except Exception:  # noqa: BLE001
            continue
        m = o.get("messages") or []
        if len(m) >= 2 and m[0].get("content", "").strip() and m[1].get("content", "").strip():
            out.append(o)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--total", type=int, default=10000)
    ap.add_argument("--out", default="data/train.jsonl")
    ap.add_argument("--eval-out", default="data/eval.jsonl")
    ap.add_argument("--rejects", default="data/rejects.jsonl")
    ap.add_argument("--eval-fraction", type=float, default=0.02)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    random.seed(args.seed)

    seen = set()
    picked = []
    stats = []
    for pat, frac, need_skel in SOURCES:
        budget = args.total if frac <= 0 else int(round(args.total * frac))
        got = 0
        files = sorted(glob.glob(pat))
        pool = []
        for f in files:
            for o in load(f):
                pool.append((f, o))
        random.shuffle(pool)
        for f, o in pool:
            if got >= budget:
                break
            asst = o["messages"][1]["content"]
            if need_skel and not has_skeleton(asst):
                continue
            k = hashlib.sha1(norm(o["messages"][0]["content"])[:400].encode()).hexdigest()
            if k in seen:
                continue
            seen.add(k)
            o.setdefault("meta", {})["src"] = Path(f).name
            picked.append(o)
            got += 1
        stats.append((Path(pat).name, got, budget))
        print("  %-40s -> %5d  (budzet %d)" % (Path(pat).name, got, budget))

    random.shuffle(picked)
    picked = picked[: args.total]
    n_eval = max(1, int(len(picked) * args.eval_fraction))
    ev, tr = picked[:n_eval], picked[n_eval:]

    for path, rows in ((args.out, tr), (args.eval_out, ev)):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    Path(args.rejects).parent.mkdir(parents=True, exist_ok=True)
    open(args.rejects, "w").close()

    print("\n=== WYBRANO: %d lekcji (train=%d, eval=%d) ===" % (len(picked), len(tr), len(ev)))
    print("train: %s\neval:  %s" % (args.out, args.eval_out))


if __name__ == "__main__":
    main()
