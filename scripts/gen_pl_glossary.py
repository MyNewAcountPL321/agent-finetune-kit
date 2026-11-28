#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generator LEKCJI TLUMACZENIOWYCH PL<->EN (slowka + zdania) dla Qwen3-Coder.

Decyzja usera (2026-11-28): rozumowanie modelu moze zostac po angielsku (tak
mysli 95% sesji Cline), ale model ma ODPOWIADAC PO POLSKU. Do tego potrzebne sa
lekcje jezykowe: angielskie slowka -> polskie odpowiedniki.

Ten skrypt buduje lekcje z GLOSARIUSZA domenowego (krypto / kod / agent / ogolne)
w trzech wariantach na termin:
  1. EN -> PL : "Przetlumacz na polski: private key" -> "klucz prywatny"
  2. PL -> EN : "Przetlumacz na angielski: klucz prywatny" -> "private key"
  3. kontekst : "Jak po polsku powiesz 'seed phrase'?" -> "fraza mnemoniczna (seed phrase)"
Plus gotowe zdania techniczne PL<->EN.

Wynik: JSONL {"messages":[{role:user},{role:assistant}]} - wchodzi do buildera
jako dodatkowe polskie zrodlo (--polish).

Uzycie:
  /home/user/ai/venv/bin/python scripts/gen_pl_glossary.py \
      --out dataset_cline/pl_glossary.jsonl --stats
"""

import argparse
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # korzen repo - dziala po klonie

# ---------------------------------------------------------------------------
# GLOSARIUSZ domenowy: (angielski, polski, kategoria)
# ---------------------------------------------------------------------------
GLOSSARY = [
    # --- kryptografia / klucze ---
    ("private key", "klucz prywatny", "kryptografia"),
    ("public key", "klucz publiczny", "kryptografia"),
    ("seed phrase", "fraza mnemoniczna", "kryptografia"),
    ("mnemonic", "mnemonik", "kryptografia"),
    ("passphrase", "hasło dodatkowe", "kryptografia"),
    ("signature", "podpis", "kryptografia"),
    ("to sign", "podpisać", "kryptografia"),
    ("to verify", "zweryfikować", "kryptografia"),
    ("hash", "skrót", "kryptografia"),
    ("to hash", "zahashować", "kryptografia"),
    ("salt", "sól", "kryptografia"),
    ("nonce", "licznik jednorazowy", "kryptografia"),
    ("entropy", "entropia", "kryptografia"),
    ("cipher", "szyfr", "kryptografia"),
    ("encryption", "szyfrowanie", "kryptografia"),
    ("decryption", "odszyfrowywanie", "kryptografia"),
    ("key derivation", "wyprowadzanie klucza", "kryptografia"),
    ("elliptic curve", "krzywa eliptyczna", "kryptografia"),
    ("scalar", "skalar", "kryptografia"),
    ("modular inverse", "odwrotność modularna", "kryptografia"),
    ("random number generator", "generator liczb losowych", "kryptografia"),
    ("side channel", "kanał boczny", "kryptografia"),
    ("key material", "materiał klucza", "kryptografia"),
    ("to derive", "wyprowadzić", "kryptografia"),
    ("checksum", "suma kontrolna", "kryptografia"),
    ("collision", "kolizja", "kryptografia"),
    ("preimage", "przeciwobraz", "kryptografia"),
    ("commitment", "zobowiązanie", "kryptografia"),
    ("proof of knowledge", "dowód wiedzy", "kryptografia"),
    ("zero-knowledge proof", "dowód wiedzy zerowej", "kryptografia"),
    ("threshold signature", "podpis progowy", "kryptografia"),
    ("multisignature", "podpis wieloskładnikowy", "kryptografia"),
    ("deterministic", "deterministyczny", "kryptografia"),
    ("to leak", "wyciekać", "kryptografia"),
    ("leakage", "wyciek", "kryptografia"),
    ("timing attack", "atak czasowy", "kryptografia"),
    ("replay attack", "atak powtórzeniowy", "kryptografia"),
    ("brute force", "atak siłowy", "kryptografia"),
    ("to brute-force", "złamać metodą siłową", "kryptografia"),

    # --- blockchain / protokol ---
    ("blockchain", "łańcuch bloków", "blockchain"),
    ("block", "blok", "blockchain"),
    ("block header", "nagłówek bloku", "blockchain"),
    ("genesis block", "blok genesis", "blockchain"),
    ("block height", "wysokość bloku", "blockchain"),
    ("mempool", "pula pamięci transakcji", "blockchain"),
    ("transaction", "transakcja", "blockchain"),
    ("transaction fee", "opłata transakcyjna", "blockchain"),
    ("confirmation", "potwierdzenie", "blockchain"),
    ("consensus", "konsensus", "blockchain"),
    ("proof of work", "dowód pracy", "blockchain"),
    ("proof of stake", "dowód stawki", "blockchain"),
    ("validator", "walidator", "blockchain"),
    ("miner", "górnik", "blockchain"),
    ("mining", "kopanie", "blockchain"),
    ("node", "węzeł", "blockchain"),
    ("full node", "pełny węzeł", "blockchain"),
    ("light client", "lekki klient", "blockchain"),
    ("peer-to-peer", "sieć równorzędna", "blockchain"),
    ("fork", "odgałęzienie", "blockchain"),
    ("reorganization", "reorganizacja łańcucha", "blockchain"),
    ("finality", "nieodwracalność", "blockchain"),
    ("state", "stan", "blockchain"),
    ("ledger", "rejestr", "blockchain"),
    ("smart contract", "inteligentny kontrakt", "blockchain"),
    ("gas", "opłata za obliczenia", "blockchain"),
    ("gas limit", "limit opłaty za obliczenia", "blockchain"),
    ("rollup", "rolka", "blockchain"),
    ("sidechain", "łańcuch boczny", "blockchain"),
    ("bridge", "most", "blockchain"),
    ("cross-chain", "międzyłańcuchowy", "blockchain"),
    ("oracle", "wyrocznia", "blockchain"),
    ("testnet", "sieć testowa", "blockchain"),
    ("mainnet", "sieć główna", "blockchain"),
    ("faucet", "kran z monetami testowymi", "blockchain"),
    ("airdrop", "zrzut tokenów", "blockchain"),
    ("staking", "stawkowanie", "blockchain"),
    ("slashing", "kara za naruszenie zasad", "blockchain"),

    # --- portfele / transakcje ---
    ("wallet", "portfel", "portfele"),
    ("hardware wallet", "portfel sprzętowy", "portfele"),
    ("hot wallet", "portfel gorący", "portfele"),
    ("cold storage", "magazyn offline", "portfele"),
    ("address", "adres", "portfele"),
    ("balance", "saldo", "portfele"),
    ("to broadcast", "rozgłosić", "portfele"),
    ("to confirm", "potwierdzić", "portfele"),
    ("unconfirmed", "niepotwierdzony", "portfele"),
    ("recipient", "odbiorca", "portfele"),
    ("sender", "nadawca", "portfele"),
    ("change address", "adres reszty", "portfele"),
    ("input", "wejście transakcji", "portfele"),
    ("output", "wyjście transakcji", "portfele"),
    ("unspent output", "niewydane wyjście", "portfele"),
    ("fee rate", "stawka opłaty", "portfele"),
    ("dust", "pył (kwota poniżej opłaty)", "portfele"),
    ("watch-only", "tylko podgląd", "portfele"),
    ("to sweep", "przenieść wszystkie środki", "portfele"),
    ("derivation path", "ścieżka wyprowadzania", "portfele"),
    ("extended public key", "rozszerzony klucz publiczny", "portfele"),
    ("extended private key", "rozszerzony klucz prywatny", "portfele"),
    ("master key", "klucz główny", "portfele"),
    ("utxo", "niewydane wyjście transakcji", "portfele"),
    ("timelock", "blokada czasowa", "portfele"),
    ("multisig wallet", "portfel wielopodpisowy", "portfele"),
    ("recovery", "odzyskiwanie", "portfele"),
    ("backup", "kopia zapasowa", "portfele"),
    ("to restore", "odtworzyć", "portfele"),

    # --- Solidity / EVM ---
    ("contract", "kontrakt", "Solidity"),
    ("function", "funkcja", "Solidity"),
    ("modifier", "modyfikator", "Solidity"),
    ("event", "zdarzenie", "Solidity"),
    ("mapping", "mapowanie", "Solidity"),
    ("storage", "pamięć trwała", "Solidity"),
    ("memory", "pamięć ulotna", "Solidity"),
    ("calldata", "dane wywołania", "Solidity"),
    ("state variable", "zmienna stanu", "Solidity"),
    ("constructor", "konstruktor", "Solidity"),
    ("inheritance", "dziedziczenie", "Solidity"),
    ("interface", "interfejs", "Solidity"),
    ("library", "biblioteka", "Solidity"),
    ("revert", "wycofanie transakcji", "Solidity"),
    ("require", "warunek wstępny", "Solidity"),
    ("overflow", "przekroczenie zakresu", "Solidity"),
    ("underflow", "zejście poniżej zera", "Solidity"),
    ("reentrancy", "ponowne wejście", "Solidity"),
    ("access control", "kontrola dostępu", "Solidity"),
    ("owner", "właściciel", "Solidity"),
    ("upgradeable", "możliwy do aktualizacji", "Solidity"),
    ("proxy", "pośrednik", "Solidity"),
    ("delegatecall", "wywołanie z delegacją", "Solidity"),
    ("allowance", "limit zatwierdzenia", "Solidity"),
    ("approve", "zatwierdzić", "Solidity"),
    ("transfer", "przelew", "Solidity"),
    ("mint", "wybić tokeny", "Solidity"),
    ("burn", "spalić tokeny", "Solidity"),
    ("liquidity", "płynność", "Solidity"),
    ("slippage", "poślizg ceny", "Solidity"),
    ("vulnerability", "podatność", "Solidity"),
    ("exploit", "wykorzystanie podatności", "Solidity"),
    ("patch", "poprawka", "Solidity"),

    # --- programowanie ogolne ---
    ("bug", "błąd", "programowanie"),
    ("to debug", "debugować", "programowanie"),
    ("stack trace", "ślad stosu", "programowanie"),
    ("exception", "wyjątek", "programowanie"),
    ("to throw", "zgłosić wyjątek", "programowanie"),
    ("to catch", "przechwycić", "programowanie"),
    ("loop", "pętla", "programowanie"),
    ("array", "tablica", "programowanie"),
    ("string", "łańcuch znaków", "programowanie"),
    ("integer", "liczba całkowita", "programowanie"),
    ("floating point", "liczba zmiennoprzecinkowa", "programowanie"),
    ("thread", "wątek", "programowanie"),
    ("lock", "blokada", "programowanie"),
    ("deadlock", "zakleszczenie", "programowanie"),
    ("race condition", "wyścig (współbieżność)", "programowanie"),
    ("buffer", "bufor", "programowanie"),
    ("to allocate", "zaalokować", "programowanie"),
    ("memory leak", "wyciek pamięci", "programowanie"),
    ("garbage collector", "odśmiecacz", "programowanie"),
    ("dependency", "zależność", "programowanie"),
    ("build", "kompilacja", "programowanie"),
    ("to deploy", "wdrożyć", "programowanie"),
    ("deployment", "wdrożenie", "programowanie"),
    ("environment variable", "zmienna środowiskowa", "programowanie"),
    ("repository", "repozytorium", "programowanie"),
    ("commit", "zatwierdzenie zmian", "programowanie"),
    ("branch", "gałąź", "programowanie"),
    ("merge", "scalenie", "programowanie"),
    ("pull request", "propozycja zmian", "programowanie"),
    ("refactor", "refaktoryzacja", "programowanie"),
    ("test coverage", "pokrycie testami", "programowanie"),
    ("unit test", "test jednostkowy", "programowanie"),
    ("integration test", "test integracyjny", "programowanie"),
    ("regression", "regresja", "programowanie"),
    ("benchmark", "test wydajności", "programowanie"),
    ("throughput", "przepustowość", "programowanie"),
    ("latency", "opóźnienie", "programowanie"),
    ("bottleneck", "wąskie gardło", "programowanie"),
    ("trade-off", "kompromis", "programowanie"),
    ("workaround", "obejście problemu", "programowanie"),
    ("edge case", "przypadek brzegowy", "programowanie"),
    ("to validate", "zwalidować", "programowanie"),
    ("to parse", "sparsować", "programowanie"),
    ("to serialize", "zserializować", "programowanie"),
    ("payload", "ładunek danych", "programowanie"),
    ("endpoint", "punkt końcowy", "programowanie"),
    ("request", "żądanie", "programowanie"),
    ("response", "odpowiedź", "programowanie"),
    ("timeout", "przekroczenie czasu", "programowanie"),
    ("retry", "ponowna próba", "programowanie"),
    ("rate limit", "limit zapytań", "programowanie"),
    ("cache", "pamięć podręczna", "programowanie"),
    ("index", "indeks", "programowanie"),
    ("query", "zapytanie", "programowanie"),
    ("schema", "schemat", "programowanie"),
    ("field", "pole", "programowanie"),
    ("nested", "zagnieżdżony", "programowanie"),
    ("to flatten", "spłaszczyć", "programowanie"),
    ("to truncate", "obciąć", "programowanie"),
    ("encoding", "kodowanie", "programowanie"),
    ("endianness", "kolejność bajtów", "programowanie"),
    ("little-endian", "od najmłodszego bajtu", "programowanie"),
    ("big-endian", "od najstarszego bajtu", "programowanie"),
    ("bit shift", "przesunięcie bitowe", "programowanie"),
    ("bitmask", "maska bitowa", "programowanie"),
    ("precision", "precyzja", "programowanie"),
    ("rounding", "zaokrąglanie", "programowanie"),
    ("to round down", "zaokrąglić w dół", "programowanie"),
    ("to round up", "zaokrąglić w górę", "programowanie"),
    ("threshold", "próg", "programowanie"),
    ("constraint", "ograniczenie", "programowanie"),
    ("assumption", "założenie", "programowanie"),
    ("requirement", "wymaganie", "programowanie"),
    ("to reproduce", "odtworzyć", "programowanie"),
    ("root cause", "przyczyna źródłowa", "programowanie"),

    # --- agent / narzedzia / Cline ---
    ("tool call", "wywołanie narzędzia", "agent"),
    ("tool", "narzędzie", "agent"),
    ("to run a command", "uruchomić polecenie", "agent"),
    ("command", "polecenie", "agent"),
    ("shell", "powłoka", "agent"),
    ("working directory", "katalog roboczy", "agent"),
    ("file path", "ścieżka do pliku", "agent"),
    ("absolute path", "ścieżka bezwzględna", "agent"),
    ("relative path", "ścieżka względna", "agent"),
    ("to read a file", "odczytać plik", "agent"),
    ("to edit a file", "edytować plik", "agent"),
    ("to search", "wyszukać", "agent"),
    ("search results", "wyniki wyszukiwania", "agent"),
    ("to fetch", "pobrać", "agent"),
    ("to inspect", "sprawdzić", "agent"),
    ("output", "wynik działania", "agent"),
    ("error output", "wyjście błędów", "agent"),
    ("exit code", "kod wyjścia", "agent"),
    ("step by step", "krok po kroku", "agent"),
    ("to verify", "zweryfikować", "agent"),
    ("to confirm the result", "potwierdzić wynik", "agent"),
    ("limitation", "ograniczenie", "agent"),
    ("to ask for clarification", "dopytać o szczegóły", "agent"),
    ("permission", "uprawnienie", "agent"),
    ("to grant access", "przyznać dostęp", "agent"),
    ("to revert changes", "wycofać zmiany", "agent"),
    ("side effect", "efekt uboczny", "agent"),
    ("to keep the user informed", "informować użytkownika", "agent"),
    ("task", "zadanie", "agent"),
    ("to complete a task", "wykonać zadanie", "agent"),
    ("to summarize", "podsumować", "agent"),
    ("summary", "podsumowanie", "agent"),
]

# --- zdania techniczne PL <-> EN (ucza skladni i stylu odpowiedzi) ---
SENTENCES = [
    ("Sprawdzę zawartość katalogu.", "I will check the contents of the directory."),
    ("Uruchomię testy jednostkowe.", "I will run the unit tests."),
    ("Kod się kompiluje bez błędów.", "The code compiles without errors."),
    ("Wystąpił błąd przekroczenia zakresu.", "An overflow error occurred."),
    ("Poprawiłem zaokrąglanie opłaty w górę.", "I fixed the fee rounding up."),
    ("Nie mam pewności, czy to API istnieje.", "I am not sure whether this API exists."),
    ("Sprawdziłem w repozytorium i nie ma tej funkcji.",
     "I checked the repository and this function does not exist."),
    ("Klucz prywatny nigdy nie może opuścić urządzenia.",
     "The private key must never leave the device."),
    ("Podpis jest weryfikowany po stronie kontraktu.",
     "The signature is verified on the contract side."),
    ("Transakcja została rozgłoszona do sieci.",
     "The transaction was broadcast to the network."),
    ("Saldo portfela jest niewystarczające.", "The wallet balance is insufficient."),
    ("Ten adres jest adresem reszty.", "This address is the change address."),
    ("Fraza mnemoniczna składa się z dwunastu słów.",
     "The mnemonic phrase consists of twelve words."),
    ("Most blokuje środki po jednej stronie.", "The bridge locks funds on one side."),
    ("Wykryłem podatność na ponowne wejście.", "I detected a reentrancy vulnerability."),
    ("Poprawka wymaga aktualizacji proxy.", "The patch requires updating the proxy."),
    ("Wynik narzędzia był obcięty.", "The tool output was truncated."),
    ("Nie udało się odtworzyć błędu.", "I could not reproduce the bug."),
    ("Przyczyna źródłowa leży w kodowaniu bajtów.",
     "The root cause lies in the byte encoding."),
    ("Założenie było błędne, więc plan się zmienił.",
     "The assumption was wrong, so the plan changed."),
    ("Najpierw przeczytam plik, potem wprowadzę zmiany.",
     "First I will read the file, then I will make changes."),
    ("Nie sprawdziłem tej ścieżki, więc jej nie potwierdzam.",
     "I did not verify this path, so I am not confirming it."),
]


def lesson(user, assistant):
    return {"messages": [{"role": "user", "content": user},
                         {"role": "assistant", "content": assistant}]}


def build_lessons(per_term=3):
    rows = []
    for en, pl, cat in GLOSSARY:
        rows.append(lesson(f"Przetłumacz na polski: {en}",
                           f"**{en}** po polsku to **{pl}**."))
        if per_term >= 2:
            rows.append(lesson(f"Przetłumacz na angielski: {pl}",
                               f"**{pl}** po angielsku to **{en}**."))
        if per_term >= 3:
            rows.append(lesson(
                f"Jak po polsku powiesz \"{en}\" w kontekście {cat}?",
                f"W kontekście {cat} **{en}** to po polsku **{pl}**."))
    for pl, en in SENTENCES:
        rows.append(lesson(f"Przetłumacz na angielski: {pl}",
                           f"Po angielsku: {en}"))
        rows.append(lesson(f"Przetłumacz na polski: {en}",
                           f"Po polsku: {pl}"))
    # lekcje "odpowiadaj po polsku" - model ma odpowiadac PL nawet gdy mysli EN
    for pl, en in SENTENCES[:10]:
        rows.append(lesson(
            f"Odpowiadaj po polsku. {en}",
            f"{pl}"))
    return rows


def main():
    ap = argparse.ArgumentParser(description="Generator lekcji tlumaczeniowych PL<->EN")
    ap.add_argument("--out", default=str(ROOT / "dataset_cline/pl_glossary.jsonl"))
    ap.add_argument("--per-term", type=int, default=3, choices=[1, 2, 3],
                    help="ile wariantow lekcji na termin")
    ap.add_argument("--shuffle", action="store_true", default=True)
    ap.add_argument("--seed", type=int, default=3407)
    ap.add_argument("--stats", action="store_true")
    args = ap.parse_args()

    random.seed(args.seed)
    rows = build_lessons(args.per_term)
    if args.shuffle:
        random.shuffle(rows)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for r in rows:
            r["meta"] = {"source": "pl_glossary"}
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"terminow w glosariuszu : {len(GLOSSARY)}")
    print(f"zdan technicznych      : {len(SENTENCES)}")
    print(f"lekcji zapisanych      : {len(rows)}  -> {args.out}")
    if args.stats:
        cats = {}
        for _, _, c in GLOSSARY:
            cats[c] = cats.get(c, 0) + 1
        print("kategorie:")
        for k, v in sorted(cats.items(), key=lambda kv: -kv[1]):
            print(f"    {k}: {v}")


if __name__ == "__main__":
    main()
