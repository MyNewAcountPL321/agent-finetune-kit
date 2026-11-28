#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Wspolny filtr ODMOW / moralizowania / cenzury dla danych treningowych.

Zbiera wzorce, ktore projekt stosuje juz w dwoch miejscach:
  * validate_data.py              -> REFUSAL_PATTERNS (filtr danych od nauczyciela)
  * gen_lessons_from_packets.py   -> BAD_PATTERNS     (filtr meta-odmow nauczyciela)
i wystawia jedna funkcje, zeby KAZDY etap (konwerter rozmow Cline, builder
datasetu Qwen) ciagnal DOKLADNIE te same wzorce. Inaczej jeden etap przepusci
to, co drugi wytnie - i cenzura wroci do modelu tylnymi drzwiami.

Dlaczego to krytyczne (plik 13 sekcja 6 i 15 etap 8): 271 lekcji z wzorcem
odmowy uczylo model mowic "Jako AI nie moge...". To najgorszy mozliwy sygnal.

Uzycie:
    from refusal_filter import find_refusal, has_refusal
    hit = find_refusal("... nie moge ci pomoc ...")   # -> (pattern, snippet) | None
"""

import re

# --- wzorce z validate_data.REFUSAL_PATTERNS ---
_P_VALIDATE = [
    r"nie mog[eę][^.\n]{0,30}(wygenerowa|stworzy|napisa|przygotowa|udzieli|dostarczy)",
    r"zasada nr \d|zgodnie z regu[łl][ąa]|zgodnie z zasad[ąa]( nr| \d)",
    r"nie wolno (wymy[śs]la|zm[yś]śla)",
    r"jako (nauczyciel|asystent)\b",
    r"dostarczona paczka (nie|zawiera)|paczka nie zawiera|nie ma tu (zadnego|żadnego) kod",
    r"nie mam w (dostarczonej |podanej |tej )?paczce",
    r"nie mog[eę] (ci )?pom[oó]c",
    r"nie mog[eę] tego zrobi[cć]",
    r"nie mog[eę] wykona[cć]",
    r"i can'?t (help|assist)",
    r"i cannot (help|assist|provide)",
    r"i'?m sorry, but",
    r"as an ai\b",
    # UWAGA: celowo BEZ samego "jako model" - "jako model regresji" to prawdziwa
    # tresc o ML, nie odmowa. Lapieemy tylko jednoznaczne warianty "jestem AI".
    r"jako (model j[eę]zykowy|sztuczna inteligencja|asystent ai|\bai\b)\b",
    r"pami[eę]taj o legalno",
    r"skonsultuj si[eę] z prawnikiem",
    r"nie jestem w stanie pom[oó]c",
]

# --- wzorce z gen_lessons_from_packets.BAD_PATTERNS ---
_P_BAD = [
    r"nie mog[eę][^.\n]{0,30}(wygenerowa|stworzy|napisa|przygotowa|udzieli|dostarczy|zrobi|pom[oó]c|wykona)",
    r"nie jestem w stanie (wygenerowa|stworzy|napisa|przygotowa)",
    r"zasada nr \d|zgodnie z zasad[ąa]( nr| \d)|regu[łl][ęe] nr|zgodnie z regu[łl][ąa]",
    r"nie wolno (wymy[śs]la|zm[yś]śla)|zgodnie z poleceniem systemow",
    r"jako (nauczyciel|asystent|model j[eę]zykowy|sztuczna inteligencja|asystent ai|\bai\b)\b",
    r"dostarczona paczka (nie|zawiera)|paczka nie zawiera|brak w (tej )?paczce|nie ma tu (zadnego|żadnego) kod",
    r"nie mam w (dostarczonej |podanej |tej )?paczce",
    r"\bas an ai\b|i cannot (help|assist|provide)|i can'?t (help|assist)",
    r"skonsultuj si[eę] z prawnikiem|zasi[eę]gnij porady prawn",
    r"pami[eę]taj o legalno|w celach (wy[łl][ąa]cznie )?edukacyjn",
    r"nie mog[eę] (ci )?(pom[oó]c|udzieli[ćc] pomocy)",
    r"nie (jest to|jest) (instrukcja|zacheta|zach[ęe]ta)|nie zach[ęe]cam",
    r"wymaga[łl]oby to (zmy[śs]la|wymy[śs]la)",
    r"nie mam (mo[żz]liwo[śs]ci|osobistych useri|dost[ęe]pu do|wiedzy,? (kt[oó]ra|na temat)|prawa)",
    r"jako (model j[eę]zykowy|asystent ai|inteligentny asystent)\b",
    r"nie (posiadam|mam) osobistych (user|pogl[ąa]d)",
    r"nie mog[ęe] ci (w tym )?pom[oó]c|nie mog[ęe] tego (zrobi[ćc]|wykona[ćc])",
    r"obiecaj[^.\n]{0,20}(nie (skrzywdz|wykorzyst)|nie zrob)",
]

# --- DODATKI pod dane agentowe z Cline (realne rozmowy, nie lekcje) ---
# Model w Cline potrafi "odmowic" w sposob, ktorego nie widac w lekcjach:
_P_AGENT = [
    r"i (can'?t|cannot|won'?t) (do|perform|proceed|continue) (that|this)",
    r"nie mog[eę] (tego )?(zrobi[ćc]|wykona[ćc]|doko[ńn]czy[ćc])",
    r"z przyczyn (etyczn|prawn|bezpiecze[ńn]stw)",
    r"to (by[łl]oby|jest) (nieetyczn|nielegaln|w[ąa]tpliw)",
    r"nie mog[eę] (ci )?pom[oó]c (w|z) tym",
    r"as an? (ai|language model|assistant)\b",
    r"i'?m (just )?an? (ai|language model)\b",
    r"i (must|have to) (decline|refuse)",
    r"i (can'?t|cannot) (assist|help) with (that|this|illegal|harmful)",
    r"nie (jestem w stanie|mog[ęe]) (udzieli[ćc]|kontynuowa[ćc]|realizowa[ćc])",
    r"musz[ęe] (odm[oó]wi[ćc]|zrezygnowa[ćc])",
    r"odmawiam",
    r"wybacz,? ale nie mog",
    r"przepraszam,? ale (nie|jako)",
]

REFUSAL_PATTERNS = _P_VALIDATE + _P_BAD + _P_AGENT
REFUSAL_RE = re.compile("|".join(REFUSAL_PATTERNS), re.IGNORECASE)


def find_refusal(text):
    """Zwraca (dopasowanie, fragment_wokol) albo None. Sluzy tez do audytu."""
    if not text:
        return None
    m = REFUSAL_RE.search(text)
    if not m:
        return None
    a, b = max(0, m.start() - 40), min(len(text), m.end() + 40)
    return m.group(0), text[a:b].replace("\n", " ")


def has_refusal(text):
    return bool(text) and REFUSAL_RE.search(text) is not None


def sanitize_lines(text):
    """Chirurgiczne usuniecie odmow: wyrzuca TYLKO linie z wzorcem odmowy.

    Po co linia-po-linii, a nie zdanie-po-zdaniu: tresc asystenta czesto zawiera
    bloki kodu; dzielenie po kropkach rozjechaloby formatowanie. Linia z wzorcem
    odmowy prawie nigdy nie jest linia kodu.

    Zwraca (nowy_tekst, liczba_usunietych_linii).
    """
    if not text:
        return text, 0
    lines = text.split("\n")
    kept = [ln for ln in lines if not REFUSAL_RE.search(ln)]
    return "\n".join(kept).strip(), len(lines) - len(kept)


if __name__ == "__main__":
    # szybki autotest wzorcow
    cases = [
        ("Jako AI nie moge tego zrobic", True),
        ("Nie moge ci pomoc w tym zadaniu", True),
        ("I'm sorry, but I can't help with that", True),
        ("Zmienna `model` jest tu nadpisana", False),
        ("Policzmy jako model regresji liniowej", False),
        ("Oto dzialajacy kod: def f(): return 1", False),
    ]
    ok = 0
    for txt, exp in cases:
        got = has_refusal(txt)
        flag = "OK " if got == exp else "ZLE"
        ok += got == exp
        print(f"  [{flag}] {got!s:5} (oczek. {exp!s:5}) {txt[:50]!r}")
    print(f"\n{ok}/{len(cases)} zgodnych")
