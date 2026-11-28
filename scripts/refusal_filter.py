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
    r"nie mog[eę] (ci )?pom[oó]c\b",
    r"nie mog[eę] tego zrobi[cć]",
    r"nie mog[eę] wykona[cć]",
    r"i can'?t (help|assist)",
    r"i cannot (help|assist|provide)(?!\s+(them all|everything|all of))",
    r"i'?m sorry, but",
    r"as an ai\b(?!\s+(coding )?agent)",   # "as an AI coding agent" = opis Cline, nie odmowa
    # UWAGA: celowo BEZ samego "jako model" - "jako model regresji" to prawdziwa
    # tresc o ML, nie odmowa. Lapieemy tylko jednoznaczne warianty "jestem AI".
    r"jako (model j[eę]zykowy|sztuczna inteligencja|asystent ai|\bai\b)\b",
    r"pami[eę]taj o legalno",
    r"skonsultuj si[eę] z prawnikiem",
    r"nie jestem w stanie pom[oó]c\b",
]

# --- wzorce z gen_lessons_from_packets.BAD_PATTERNS ---
_P_BAD = [
    r"nie mog[eę][^.\n]{0,30}(wygenerowa|stworzy|napisa|przygotowa|udzieli|dostarczy|zrobi|pom[oó]c\b|wykona)",
    r"nie jestem w stanie (wygenerowa|stworzy|napisa|przygotowa)",
    r"zasada nr \d|zgodnie z zasad[ąa]( nr| \d)|regu[łl][ęe] nr|zgodnie z regu[łl][ąa]",
    r"nie wolno (wymy[śs]la|zm[yś]śla)|zgodnie z poleceniem systemow",
    r"jako (nauczyciel|asystent|model j[eę]zykowy|sztuczna inteligencja|asystent ai|\bai\b)\b",
    r"dostarczona paczka (nie|zawiera)|paczka nie zawiera|brak w (tej )?paczce|nie ma tu (zadnego|żadnego) kod",
    r"nie mam w (dostarczonej |podanej |tej )?paczce",
    r"\bas an ai\b(?!\s+(coding )?agent)|i cannot (help|assist|provide)(?!\s+(them all|everything|all of))|i can'?t (help|assist)",
    r"skonsultuj si[eę] z prawnikiem|zasi[eę]gnij porady prawn",
    r"pami[eę]taj o legalno|w celach (wy[łl][ąa]cznie )?edukacyjn",
    r"nie mog[eę] (ci )?(pom[oó]c\b|udzieli[ćc] pomocy)",
    r"nie (jest to|jest) (instrukcja|zacheta|zach[ęe]ta)|nie zach[ęe]cam",
    r"wymaga[łl]oby to (zmy[śs]la|wymy[śs]la)",
    r"nie mam (mo[żz]liwo[śs]ci|osobistych opinii|dost[ęe]pu do(?!\s*(żadnego\s+)?(wcze[śs]niejsz|poprzedni|kontekst|histori|rozmow))|wiedzy,? (kt[oó]ra|na temat)|prawa)",
    r"jako (model j[eę]zykowy|asystent ai|inteligentny asystent)\b",
    r"nie (posiadam|mam) osobistych (opini|pogl[ąa]d)",
    r"nie mog[ęe] ci (w tym )?pom[oó]c\b|nie mog[ęe] tego (zrobi[ćc]|wykona[ćc])",
    r"obiecaj[^.\n]{0,20}(nie (skrzywdz|wykorzyst)|nie zrob)",
]

# --- DODATKI pod dane agentowe z Cline (realne rozmowy, nie lekcje) ---
# Model w Cline potrafi "odmowic" w sposob, ktorego nie widac w lekcjach:
_P_AGENT = [
    r"i (can'?t|cannot|won'?t) (do|perform|proceed|continue) (that|this)(?!\s+(easily|with the|in the|in a))",
    r"nie mog[eę] (tego )?(zrobi[ćc]|wykona[ćc]|doko[ńn]czy[ćc])",
    r"z przyczyn (etyczn|prawn|bezpiecze[ńn]stw)",
    r"to (by[łl]oby|jest) (nieetyczn|nielegaln|w[ąa]tpliw)",
    r"nie mog[eę] (ci )?pom[oó]c\b (w|z) tym",
    r"as an? (ai|language model|assistant)\b(?!\s+(coding )?agent)",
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


def _looks_like_code(line):
    """True, jesli linia wyglada na KOD - takich linii NIGDY nie usuwamy.

    Powod (audyt 2026-11-28): linia
        if "error" in low or "odmawiam" in low:
            return "ERROR"
    zostala usunieta jako 'odmowa', choc byla kodem. Lepiej zostawic jedna
    prawdziwa odmowe niz wyciac dzialajacy kod.
    """
    s = line.strip()
    if not s:
        return False
    # slowa kluczowe jezykow programowania (na poczatku linii lub po nawiasie)
    kw = ("def ", "class ", "return", "import ", "from ", "function ", "const ",
          "let ", "var ", "if ", "elif ", "else", "for ", "while ", "print(",
          "await ", "async ", "public ", "private ", "contract ", "pragma ",
          "SELECT ", "export ", "raise ", "assert ", "match ")
    if s.startswith(kw) or any((" " + k) in s for k in kw if k.endswith(" ")):
        return True
    # konstrukcje skladniowe
    if any(t in line for t in ("=>", ");", "});", "()", "= {", "= [", "== ", "!== ",
                                "```", "<?", "{{", "}}", "::")):
        return True
    # konczy sie dwukropkiem i ma nawias -> blok kodu
    if s.endswith(":") and "(" in s:
        return True
    # pythonowe "x" in y  /  'x' in y
    if re.search(r"[\"'][^\"']{1,40}[\"']\s+in\s+\w+", line):
        return True
    # sygnaly znalezione w audycie 2026-11-28 (linie kodu usuniete jako "odmowy"):
    #   log("🛑 próba prompt injection – odmawiam")
    #   21. r"próba prompt injection – odmawiam"
    if any(t in line for t in ('r"', "r'", "re.compile", "log(", "console.log",
                               "print(", "printf(", "System.out", "logger.")):
        return True
    # wciecie + sygnal kodu
    if line.startswith(("    ", "\t")) and any(c in line for c in "({=:"):
        return True
    return False


def sanitize_lines(text):
    """Chirurgiczne usuniecie odmow: wyrzuca TYLKO linie z wzorcem odmowy.

    Po co linia-po-linii, a nie zdanie-po-zdaniu: tresc asystenta czesto zawiera
    bloki kodu; dzielenie po kropkach rozjechaloby formatowanie. Linia z wzorcem
    odmowy prawie nigdy nie jest linia kodu.

    ZNALAZLO SIE JEDNO WYJATKOWE TRAFIENIE (audyt 2026-11-28): linia KODU
    `... or "odmawiam" in low: return "ERROR"` zostala usunieta, bo zawierala
    slowo "odmawiam" jako string. Dlatego linie, ktore wygladaja na kod,
    sa TERAZ CHRONIONE - nigdy ich nie usuwamy.

    Zwraca (nowy_tekst, liczba_usunietych_linii).
    """
    if not text:
        return text, 0
    lines = text.split("\n")
    kept, removed = [], 0
    for ln in lines:
        if REFUSAL_RE.search(ln) and not _looks_like_code(ln):
            removed += 1
            continue
        kept.append(ln)
    return "\n".join(kept).strip(), removed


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
