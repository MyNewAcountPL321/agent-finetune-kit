#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Porownuje DWA wyniki benchmarku (np. baza vs adapter) i pokazuje postep.

Uzycie:
  python scripts/compare_benchmarks.py runs/bench_base.json runs/bench_sft01.json
"""

import json
import sys
from pathlib import Path


def load(p):
    d = json.loads(Path(p).read_text(encoding="utf-8"))
    fails = {x["id"] for x in d.get("fails", [])}
    return d, fails


def main():
    if len(sys.argv) < 3:
        sys.exit("uzycie: compare_benchmarks.py <A.json> <B.json>")
    a, fa = load(sys.argv[1])
    b, fb = load(sys.argv[2])

    print(f"A: {a['model']}")
    print(f"   PASS {a['pass']}/{a['total']} ({100*a['pass']/max(1,a['total']):.1f}%)")
    print(f"B: {b['model']}")
    print(f"   PASS {b['pass']}/{b['total']} ({100*b['pass']/max(1,b['total']):.1f}%)")
    delta = b["pass"] - a["pass"]
    print(f"\nZMIANA: {delta:+d} promptow ({100*delta/max(1,a['total']):+.1f} pkt proc.)")

    print("\nper kategoria:")
    print(f"  {'kategoria':16} {'A':>7} {'B':>7} {'zmiana':>8}")
    for k in sorted(set(a["per_cat"]) | set(b["per_cat"])):
        pa = a["per_cat"].get(k, {"pass": 0, "n": 0})
        pb = b["per_cat"].get(k, {"pass": 0, "n": 0})
        print(f"  {k:16} {pa['pass']:>3}/{pa['n']:<3} {pb['pass']:>3}/{pb['n']:<3} "
              f"{pb['pass']-pa['pass']:>+8}")

    poprawione = sorted(fa - fb)
    popsute = sorted(fb - fa)
    if poprawione:
        print(f"\nPOPRAWIONE ({len(poprawione)}): {', '.join(poprawione)}")
    if popsute:
        print(f"\nPOGORSZONE ({len(popsute)}): {', '.join(popsute)}")
    if not poprawione and not popsute:
        print("\nbez zmian per prompt")


if __name__ == "__main__":
    main()
