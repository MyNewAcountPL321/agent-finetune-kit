#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SANITYZATOR LEKCJI: zamienia kontekst produkcyjny na hipotetyczny.

Po co: lekcje pisane "z zycia" wyciekaja wiecej niz sciezki i IP - ujawniaja
ARCHITEKTURE wewnetrznego systemu ("w naszym serwisie", "nasz relayer",
"zapisujemy secnonce w redis"), parametry operacyjne ("koordynator nie
odpowie w 30s") i procesy zespolu ("ktos w PR napisal").

Zasada (za SANITIZE_CHECKLIST.md pkt 8.4):
    PISZ JAKO HIPOTEZE, NIE JAKO RAPORT Z INCYDENTU.

Zamiany sa jawne (para before/after) - nic nie dzieje sie "magicznie",
wiec mozesz przejrzec kazda zmiane.

Uzycie:
  python scripts/sanitize_lessons.py --dry-run      # pokaz co by zmienil
  python scripts/sanitize_lessons.py                # zastosuj
  python scripts/sanitize_lessons.py --check        # tylko sprawdz (exit 1)
"""

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # korzen repo - dziala po klonie

# =============================================================================
#  ZAMIANY: (plik, before, after)
#  Kolejnosc ma znaczenie - dluzsze wzorce PRZED krotszymi.
# =============================================================================
_MUSIG_SECNONCE_BEFORE = (
    'code review: w naszym serwisie MuSig2 (oparty o reference.py z bip-0327) '
    'jak koordynator nie odpowie w 30s, robimy retry podpisu. zeby nie robic '
    "nowej rundy nonce'ow (latencja), zapisujemy secnonce w redis jako bytes "
    "i przy retry robimy `musig.sign(bytearray(stored), sk, new_ctx)`. "
    'dziala, testy zielone. ktos w PR napisal ze to "katastrofa" - przesada?'
)
_MUSIG_SECNONCE_AFTER = (
    'code review: system 2-of-2 MuSig2 (na bazie `reference.py` z BIP-327). '
    'Zalozenie: gdy koordynator nie odpowie w zalozonym czasie, strona robi '
    "retry podpisu. Zeby nie powtarzac rundy nonce'ow (latencja), secnonce "
    "jest utrwalany w magazynie klucz-wartosc jako bajty, a przy retry "
    "wywolywane jest `musig.sign(bytearray(stored), sk, new_ctx)`. "
    'Testy przechodza. Recenzent twierdzi, ze to "katastrofa" - przesada?'
)

_DWA_SERWISY_BEFORE = (
    "2-of-2 MuSig2 na taproot (key path) - mamy dwa serwisy podpisujace "
    "w pythonie na podstawie reference.py z bip-0327. problem: serwis A i B "
    "licza INNY klucz zbiorczy"
)
_DWA_SERWISY_AFTER = (
    "2-of-2 MuSig2 na taproot (key path) - dwie strony podpisujace "
    "w Pythonie, na podstawie `reference.py` z BIP-327. Problem: strona A i B "
    "licza INNY klucz zbiorczy"
)

ZAMIANY = [
    # --- opus_bitcoin_bips_ref: lekcja o reuse secnonce (najgorszy wyciek) ---
    ("examples/lekcje_opus/opus_bitcoin_bips_ref.jsonl",
     _MUSIG_SECNONCE_BEFORE, _MUSIG_SECNONCE_AFTER),
    ("examples/lekcje_opus/opus_bitcoin_bips_ref.txt",
     _MUSIG_SECNONCE_BEFORE, _MUSIG_SECNONCE_AFTER),
    # --- ta sama lekcja: opis dwoch serwisow podpisujacych ---
    ("examples/lekcje_opus/opus_bitcoin_bips_ref.jsonl",
     _DWA_SERWISY_BEFORE, _DWA_SERWISY_AFTER),
    ("examples/lekcje_opus/opus_bitcoin_bips_ref.txt",
     _DWA_SERWISY_BEFORE, _DWA_SERWISY_AFTER),
    # --- packets_wallet: gasless withdraw ticket + relayer ---
    ("examples/lekcje_deepseek/packets_wallet.jsonl",
     "mamy gasless withdraw ticket - user podpisuje wiadomosc off-chain, "
     "nasz relayer wysyla tx i placi gas. ticket ma account, to, amountWei, "
     "nonce.",
     "gasless withdraw ticket - uzytkownik podpisuje wiadomosc off-chain, "
     "relayer wysyla tx i placi gas. Ticket zawiera account, to, amountWei, "
     "nonce."),
    ("examples/lekcje_deepseek/packets_wallet.jsonl",
     "problem: ktos z zespolu zauwazyl, ze podpis wygenerowany na baseSepolia "
     "przechodzi u nas na opSepolia.",
     "problem: podpis wygenerowany na baseSepolia przechodzi na opSepolia."),
    # --- opus_bitcoin_bips_ref: lekcja o silent payments (BIP352) ---
    ("examples/lekcje_opus/opus_bitcoin_bips_ref.jsonl",
     "w naszym portfelu", "w portfelu"),
    ("examples/lekcje_opus/opus_bitcoin_bips_ref.txt",
     "w naszym portfelu", "w portfelu"),
    # --- packets_wallet: dwa backendy storage ---
    ("examples/lekcje_deepseek/packets_wallet.jsonl",
     "trzeci i ostatni. mamy dwa backendy: 'idb' i 'keyValue'.",
     "trzeci i ostatni. Dwa backendy storage: 'idb' i 'keyValue'."),
    # --- packets_wallet: "nasz backend" (pierwsza osoba) ---
    # UWAGA: w JSONL tresc jest ODESCAPOWANA, wiec bez backslashy przed cudzyslowem.
    ("examples/lekcje_deepseek/packets_wallet.jsonl",
     'ten sam nonce - i nasz backend mowi "signature ok". dla nas to znaczy',
     'ten sam nonce - i backend odpowiada "signature ok". to znaczy'),
    # --- packets_bridge: nazwa WEWNETRZNEGO skilla i sciezka do niego ---
    ("examples/lekcje_deepseek/packets_bridge.jsonl",
     "crypto-market-rank", "<skill>"),
    ("examples/lekcje_deepseek/packets_bridge.jsonl",
     "'token-rank'", "'<skill-command>'"),
    ("examples/lekcje_deepseek/packets_bridge.jsonl",
     "`token-rank`", "`<skill-command>`"),
    # catch-all: pozostale wystapienia bez cudzyslowow (nazwy plikow testowych,
    # komentarze w kodzie). MUSI byc PO wariantach z cudzyslowami.
    ("examples/lekcje_deepseek/packets_bridge.jsonl",
     "token-rank", "<skill-command>"),
]


def _podmien_w_jsonl(p, before, after, dry_run, check):
    """Podmiana w JSONL: parsujemy, podmieniamy w messages[].content, zapisujemy.

    Dlaczego nie zwykly replace na tekscie: w JSONL cudzyslowy sa escapowane
    (\\"katastrofa\\"), wiec dopasowanie surowego tekstu zawodzi. Parsowanie
    JSON-a omija ten problem calkowicie.
    """
    zmiany = 0
    out = []
    with open(p, encoding="utf-8") as f:
        for l in f:
            if not l.strip():
                out.append(l)
                continue
            r = json.loads(l)
            for m in r.get("messages", []):
                c = m.get("content")
                if isinstance(c, str) and before in c:
                    n = c.count(before)
                    zmiany += n
                    if not check and not dry_run:
                        m["content"] = c.replace(before, after)
            out.append(json.dumps(r, ensure_ascii=False) + "\n")
    if zmiany and not check and not dry_run:
        with open(p, "w", encoding="utf-8") as f:
            f.writelines(out)
    return zmiany


def _podmien_w_txt(p, before, after, dry_run, check):
    txt = p.read_text(encoding="utf-8")
    if before not in txt:
        return 0
    n = txt.count(before)
    if zmiany := n:
        if not check and not dry_run:
            p.write_text(txt.replace(before, after), encoding="utf-8")
    return zmiany


def zastosuj(dry_run=False, check=False):
    zmienione = 0
    for plik, before, after in ZAMIANY:
        p = ROOT / plik
        if not p.exists():
            print(f"  POMINIETO (brak pliku): {plik}")
            continue
        if p.suffix == ".jsonl":
            n = _podmien_w_jsonl(p, before, after, dry_run, check)
        else:
            n = _podmien_w_txt(p, before, after, dry_run, check)
        if not n:
            continue
        zmienione += n
        if check:
            print(f"  WYCIEK: {plik} ({n}x)")
            print(f"      {before[:70]}...")
        elif dry_run:
            print(f"  [dry] {plik} ({n}x)")
            print(f"        - {before[:70]}...")
            print(f"        + {after[:70]}...")
        else:
            print(f"  ZAMIENIONO {plik} ({n}x)")

    if check:
        if zmienione:
            print(f"\nZNALEZIONO {zmienione} wyciekow kontekstu produkcyjnego.")
            return 1
        print("\nCZYSTO - brak wyciekow kontekstu produkcyjnego.")
        return 0

    print(f"\nzamienione: {zmienione}" + (" (dry-run, nic nie zapisano)" if dry_run else ""))
    return 0


def waliduj():
    """Po zamianach JSONL musi sie nadal parsowac."""
    bledy = 0
    for plik in sorted((ROOT / "examples").rglob("*.jsonl")):
        try:
            with open(plik, encoding="utf-8") as f:
                for i, l in enumerate(f, 1):
                    if l.strip():
                        json.loads(l)
        except Exception as e:  # noqa: BLE001
            print(f"  BLAD JSON {plik.relative_to(ROOT)}:{i}: {e}")
            bledy += 1
    if bledy:
        print(f"\n{bledy} plikow z blednym JSON - NAPRAW przed commitem!")
        return 1
    print("\nJSONL: wszystkie pliki parsuja sie poprawnie.")
    return 0


def scan_all():
    """Skanuje WSZYSTKIE pliki examples/ na wzorce kontekstu produkcyjnego.

    Dlaczego osobno od ZAMIANY: ZAMIANY to konkretne, znane przypadki
    (para before/after). Ten skan lapie NOWE lekcje, ktorych jeszcze nie ma
    na liscie. Podzial na poziomy, bo czesc wzorcow bywa uzyta w sposob
    ogolny (np. "w produkcji" w lekcji o deployu).

    Zwraca 1, jesli sa trafienia MOCNE; 0 gdy tylko slabe/brak.
    """
    MOCNE = [
        (r"naszym serwisie|naszej aplikacji|nasz[ae] firm[ay]", "pierwsza osoba o wlasnym systemie"),
        (r"nasz\s+(koordynator|relayer|worker|bundler|backend)", "wewnetrzny komponent"),
        (r"mamy\s+(dwa|trzy|kilka)\s+(serwis|backend|modul)", "topologia systemu"),
        (r"ktos w PR\b|na code review|w PR napisal", "proces zespolu"),
        (r"u nas\s+(w|na|sie|dziala)", "pierwsza osoba"),
    ]
    SLABE = [
        (r"\bw produkcji\b|\bna produkcji\b", "srodowisko produkcyjne"),
        (r"\bu nas\b", "pierwsza osoba"),
    ]

    mocne_hits, slabe_hits = [], []
    for plik in sorted((ROOT / "examples").rglob("*")):
        if not plik.is_file() or plik.suffix not in (".jsonl", ".txt", ".md"):
            continue
        try:
            txt = plik.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = plik.relative_to(ROOT)
        for wzor, opis in MOCNE:
            for m in re.finditer(wzor, txt, re.I):
                a = max(0, m.start() - 45)
                mocne_hits.append((str(rel), opis, txt[a:m.end() + 45].replace("\n", " ")))
        for wzor, opis in SLABE:
            for m in re.finditer(wzor, txt, re.I):
                a = max(0, m.start() - 45)
                slabe_hits.append((str(rel), opis, txt[a:m.end() + 45].replace("\n", " ")))

    if slabe_hits:
        print(f"OSTRZEZENIE: {len(slabe_hits)} slabych trafien (sprawdz recznie):")
        for rel, opis, frag in slabe_hits[:5]:
            print(f"  {rel} [{opis}]")
            print(f"      ...{frag}...")

    if mocne_hits:
        print(f"\nWYCIEK KONTEKSTU: {len(mocne_hits)} mocnych trafien:")
        for rel, opis, frag in mocne_hits[:10]:
            print(f"  {rel} [{opis}]")
            print(f"      ...{frag}...")
        print("\nPopraw lekcje (pisz jako hipoteze) albo dopisz wyjatek.")
        return 1

    print(f"\nCZYSTO - brak mocnych wyciekow kontekstu (slabych: {len(slabe_hits)}).")
    return 0


def main():
    ap = argparse.ArgumentParser(description="Sanityzator przykladow lekcji")
    ap.add_argument("--dry-run", action="store_true", help="pokaz zmiany, nie zapisuj")
    ap.add_argument("--check", action="store_true", help="tylko sprawdz znane przypadki (exit 1)")
    ap.add_argument("--scan", action="store_true", help="skanuj WSZYSTKIE pliki examples/")
    ap.add_argument("--no-walidate", action="store_true", help="pomin walidacje JSONL")
    args = ap.parse_args()

    if args.scan:
        return scan_all()

    rc = zastosuj(dry_run=args.dry_run, check=args.check)
    if rc or args.check or args.dry_run or args.no_walidate:
        return rc
    return waliduj()


if __name__ == "__main__":
    sys.exit(main())
