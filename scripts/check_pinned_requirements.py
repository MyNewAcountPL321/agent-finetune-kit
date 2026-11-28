#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sprawdza, czy requirements.txt ma WSZYSTKIE wersje przypiete.

Po co: bez pinow klon repo za pol roku dostaje inne API (Unsloth/TRL zmieniaja
sie miedzy wersjami) i trening pada na czyms, co "dzialalo u autora".
Ten skrypt uruchamia sie w CI (.github/workflows/ci.yml) - jesli ktos doda
zaleznosc bez wersji, build sie wywali z czytelnym komunikatem.

Uzycie:
  python scripts/check_pinned_requirements.py            # requirements.txt
  python scripts/check_pinned_requirements.py plik.txt

Kod wyjscia: 0 = wszystko przypiete, 1 = znaleziono nieprzypiete.
"""

import re
import sys
from pathlib import Path

# nazwa[extras] opcjonalnie, potem operator, potem wersja
REQ_RE = re.compile(r"^(?P<name>[A-Za-z0-9_.\-]+)(?P<extras>\[[^\]]*\])?"
                    r"(?P<op>==|>=|<=|~=|!=|>|<)?(?P<ver>.*)$")


def check(path):
    """Zwraca (przypiete, nieprzypiete) - listy (nazwa, linia_nr, tresc)."""
    pinned, unpinned = [], []
    for nr, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        # opcje pip (-r, --index-url) pomijamy
        if line.startswith("-"):
            continue
        m = REQ_RE.match(line)
        if not m:
            unpinned.append((line, nr, raw.strip()))
            continue
        if m.group("op") == "==" and m.group("ver").strip():
            pinned.append((m.group("name"), nr, line))
        else:
            unpinned.append((m.group("name"), nr, line))
    return pinned, unpinned


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "requirements.txt"
    if not Path(path).exists():
        print(f"BLAD: nie ma pliku {path}")
        return 1

    pinned, unpinned = check(path)
    print(f"{path}: przypiete {len(pinned)}, nieprzypiete {len(unpinned)}")

    if unpinned:
        print("\nNIEPRZYPJETE ZALEZNOSCI (dodaj ==wersja):")
        for name, nr, line in unpinned:
            print(f"  linia {nr:3}: {line}")
        print("\nPowod: bez pinow klon repo za pol roku dostanie inne API")
        print("(Unsloth/TRL zmieniaja sie miedzy wersjami) i trening padnie.")
        print("Wersje wez z dzialajacego srodowiska:  pip freeze | grep -i <nazwa>")
        return 1

    print("OK - wszystkie zaleznosci maja przypieta wersje.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
