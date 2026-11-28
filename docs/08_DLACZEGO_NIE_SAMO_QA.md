=====================================================================
 08 - DLACZEGO NIE SAMO "PYTANIE -> GOTOWA ODPOWIEDZ" + PRZYKLAD
=====================================================================
Ten plik POPRAWIA i UZUPELNIA pliki 03-05. Jesli sie roznia - ten wygrywa.

Masz racje w waznym punkcie. Ale zeby nie uczyc sie zlej lekcji,
rozdzielmy, co jest prawda, a co uproszczeniem.

---------------------------------------------------------------------
 1. CO JEST PRAWDA
---------------------------------------------------------------------
 * Fine-tuning (SFT) na gotowych odpowiedziach z FAKTAMI, ktorych model
   nie zna, uczy go mowic pewnie rzeczy, ktorych nie wie - i to
   zwieksza halucynacje. (Badanie Gekhman i in. 2024, "Does Fine-Tuning
   LLMs on New Knowledge Encourage Hallucinations?" - cytuje z pamieci,
   sprawdz tytul w Google Scholar.)
 * SFT glownie uczy STYLU i FORMATU odpowiedzi, a wiedza pochodzi z
   pre-treningu (praca "LIMA: Less Is More for Alignment", 2023 - tez
   z pamieci).
 * Jesli nauczyciel daje tylko "pytanie -> gotowy kod", uczen uczy sie
   BRZMIEC jak ekspert, a nie ROZUMIEC. Gdy trafi na nowe zadanie,
   odtwarza ksztalt odpowiedzi i wymysla szczegoly.

 CO NIE JEST PRAWDA: ze same pary pytanie-odpowiedz sa zle. Kazdy model
 czatowy (lacznie ze mna) powstal na takich parach. Roznica jest w tym:
   (a) CO jest w odpowiedzi - same fakty/kod, czy proces rozumowania
       i weryfikacja,
   (b) SKAD model bierze fakty - z pamieci wag, czy z dokumentacji
       podanej w pytaniu,
   (c) CZY ktos sprawdzil, ze odpowiedz dziala.
 Nie ma "magicznego innego formatu". Jest inny SPOSOB TWORZENIA DANYCH.

---------------------------------------------------------------------
 2. NOWY PLAN: TRZY ETAPY (zamiast jednego SFT)
---------------------------------------------------------------------
 ETAP A - CZYTANIE (wiedza)                    skrypt: make_cpt_corpus.py
   Model czyta surowy kod, testy i dokumentacje - bez pytan i odpowiedzi,
   jak przy pre-treningu. Uczy sie, jak WYGLADAJA biblioteki krypto.
   To jest miejsce, gdzie wchodzi wiedza o API, a nie w "lekcjach".
   Uczciwie: LoRA na 11B wstrzykuje tu niewiele wiedzy (uczy sie i
   zapomina mniej niz pelny fine-tuning). Traktuj to jako "osluchanie"
   z kodem; pewna wiedze da Ci RAG (pkt 6).

 ETAP B - LEKCJE Z ROZUMOWANIEM (proces)        pliki: 03, 08
   Nie "oto gotowa odpowiedz", tylko: zrozumienie -> hipoteza/plan ->
   kod -> test -> pulapki. Plus trzy rodzaje lekcji, ktorych brakowalo:
     1. lekcje Z KONTEKSTEM: dokumentacja jest w pytaniu, odpowiedz sie
        na niej opiera (model uczy sie CZYTAC docs, nie pamietac),
     2. lekcje "NIE WIEM, SPRAWDZ": odpowiedz mowi, co jest pewne, a co
        do weryfikacji (uczy uczciwosci zamiast halucynacji),
     3. lekcje Z NIEUDANA PROBA: pierwsza hipoteza nie dziala, dlaczego,
        poprawka (uczy debugowania, a nie "od razu dobrze").
   Kod w lekcjach jest URUCHOMIONY i przeszedl testy (exec_filter.py).

 ETAP C - SAMODZIELNE ROZWIAZYWANIE           skrypt: rejection_sample.py
   Tu model "mysli sam". Dostaje zadanie bez gotowej odpowiedzi, generuje
   8 prob (z losowoscia), niezalezny TEST odrzuca bledne, a przechodzace
   trafiaja do kolejnej rundy treningu. Model uczy sie na wlasnych
   dzialajacych rozwiazaniach. To ta sama idea co "uczenie ze wzmocnieniem
   z weryfikowalna nagroda", ktora stoi za modelami rozumujacymi (np.
   DeepSeek-R1) - tu w prostej, wykonalnej na jednej karcie wersji.
   Dziala TYLKO tam, gdzie masz test (Python od reki; JS/Solidity po
   dopisaniu node/forge). Test = zrodlo prawdy, nie usera nauczyciela.

 TLO: RAG - w pracy wklejasz modelowi aktualny fragment dokumentacji.
   Najpewniejsza obrona przed halucynacja API (plik 06, krok 4).

---------------------------------------------------------------------
 3. PRZYKLAD NA PRAWDZIWYM KODZIE
---------------------------------------------------------------------
 Zadanie: adres Bitcoin (P2PKH) z klucza prywatnego, bez bibliotek.
 Kod napisalem i URUCHOMILEM. Wektory testowe (klucz prywatny = 1 ->
 adresy 1BgGZ9tc... i 1EHNa6Q4...) sa publiczne i wynik sie zgodzil.

 ---- WERSJA ZLA: "gole Q&A" (tak NIE rob) ----
   user:      zrob adres btc z klucza prywatnego
   assistant: ```python
              def addr(k): ... (sam kod, 40 linii)
              ```
              Gotowe! Uzyj funkcji addr.
 Czego uczy sie z tego model: kształtu odpowiedzi "krotki kod +
 pewne zakonczenie". Nie uczy sie: zalozen (mainnet? skompresowany?),
 weryfikacji, pulapek, ani tego, co zrobic, gdy cos nie wychodzi.
 Nastepnym razem poda pewnie wygladajacy, a bledny kod (np. bez
 wiodacych zer w Base58).

 ---- WERSJA DOBRA: plik examples\przyklad_lekcje.jsonl ----
 Trzy lekcje, kazda uczy czego innego. Otworz plik i przeczytaj je
 w calosci (to JSONL - jedna lekcja na linie; najwygodniej w VS Code,
 Ctrl+Shift+P -> "Format Document" albo wklej linie do jsonformatter).

 LEKCJA 1 (budowa modulu, polecenie niechlujne po polsku):
   "zrob mi adres btc z klucza prywatnego, ale sam, bez bibliotek..."
   Odpowiedz: ## Zrozumienie (nazywa zalozenia: mainnet, skompresowany,
   tylko hashlib) -> ## Plan (5 krokow od klucza do Base58) ->
   ## Rozwiazanie (pelny, uruchamialny kod) -> ## Weryfikacja
   (wektory testowe + oczekiwany wynik "wszystkie testy OK") ->
   ## Pulapki (wiodace zera, dwa adresy z jednego klucza, ripemd160
   w OpenSSL 3, kod edukacyjny nie dla prawdziwych kluczy).
   Uczy: rozumienia polecen, planowania, weryfikacji wektorami.

 LEKCJA 2 (naprawa bledu - z NIEUDANA PROBA):
   Uzytkownik: "adres mi sie nie zaczyna od 1" + jego kod.
   Odpowiedz stawia hipoteze z objawu (brakuje dokladnie jednego znaku
   -> wiodace zero), pokazuje pierwsza BLEDNA probe (zmiana alfabetu)
   i dlaczego nie pomaga, potem prawdziwa przyczyne (int.from_bytes
   gubi wiodace zera) i poprawke + test regresyjny.
   Uwaga: bledna proba jest w bloku ```python-niedzialajacy - dzieki
   temu exec_filter jej NIE uruchamia, a model widzi roznice.
   Uczy: diagnozy "objaw -> hipoteza -> test", nie zgadywania.
   (Blad jest prawdziwy: wersje bez paddingu faktycznie nie przechodza
   testu - sprawdzilem.)

 LEKCJA 3 (NIE WIEM, SPRAWDZ):
   "podaj dokladna sygnature psbt.addInput w najnowszym bitcoinjs-lib".
   Odpowiedz oddziela to, co pewne koncepcyjnie, od tego, czego nie
   moze wiedziec (typy w nowszych wersjach), i mowi gdzie sprawdzic
   w 2 minuty. Uczy: uczciwosci. Celuj w ok. 10-15% takich lekcji.

 Wszystkie trzy przeszly validate_data.py. Lekcje 1 i 2 przeszly
 exec_filter.py (kod uruchomiony, testy OK); lekcja 3 jest JS - pominieta
 przez filtr Pythona (sprawdza sie ja recznie lub node).

 ---- ETAP C na tym samym przykladzie ----
 Plik examples\przyklad_zadania.jsonl: zadanie BEZ gotowej odpowiedzi
 + ukryty test. Twoj dotrenowany model dostaje tylko "prompt", pisze
 8 wersji; rejection_sample.py doklejia test i zostawia te, ktore
 przechodza. Statystyka "ile z 8" pokazuje, gdzie model jest slaby
 (0/8) a gdzie to dla niego banal (8/8).

---------------------------------------------------------------------
 4. LEKCJE Z KONTEKSTEM (typ 10 - dodaj do pliku 03, czesc C)
---------------------------------------------------------------------
 Prompt dla nauczyciela:
   Oto paczka dokumentacji i kodu: [PACZKA]. Wygeneruj 10 lekcji, w
   ktorych tresc pytania uzytkownika ZACZYNA SIE blokiem
     [DOKUMENTACJA]
     <wklejony fragment z paczki, 20-80 linii>
     [POLECENIE]
     <polecenie uzytkownika, po polsku, czasem niechlujne>
   a odpowiedz opiera sie WYLACZNIE na tym fragmencie (cytuje nazwy
   funkcji z niego). W co czwartej lekcji polecenie dotyczy czegos,
   czego fragment NIE zawiera - wtedy odpowiedz mowi "w podanej
   dokumentacji tego nie ma" i wskazuje, czego brakuje.
 Po co: model uczy sie nawyku "najpierw czytam to, co dostalem",
 zamiast przypominac sobie z wag. W pracy z RAG to dziala wprost.

---------------------------------------------------------------------
 5. KOLEJNOSC PRACY (z komendami)
---------------------------------------------------------------------
 (WSL, w venv; sciezki jak w pliku 04)
 1) Etap A - czytanie:
      python scripts/make_cpt_corpus.py --packets packets \
          --out data/cpt_corpus.jsonl --groups bitcoin evm crosschain
      python scripts/train.py --train data/cpt_corpus.jsonl \
          --out runs/cpt01 --epochs 1 --lr 5e-5 --rank 64 --max-seq 4096
    (train.py sam wykrywa pole "text" i trenuje na surowym tekscie.)
    Skrypt wypisze, ile jest tokenow. Jesli to < 5 mln, daj
    --epochs 2; to tylko "osluchanie", nie rob z tego dlugiego etapu.
 2) Etap B - lekcje:
      (nauczyciel -> teacher_out -> validate_data.py ->
       exec_filter.py -> data/train.jsonl)
      python scripts/train.py --train data/train.jsonl \
          --eval data/eval.jsonl --out runs/sft01 \
          --continue-from runs/cpt01/adapter --lr 1e-4 --epochs 2
 3) Test (plik 07) i zebranie slabych miejsc.
 4) Etap C - samodzielne rozwiazywanie:
      - przygotuj data/tasks.jsonl (zadanie + test; wzor w examples;
        nauczyciel pisze je hurtem: "dla kazdej lekcji z pliku X
        napisz zadanie bez rozwiazania i test z publicznych wektorow"),
      - wyeksportuj model (plik 06), uruchom Ollame, potem:
      python scripts/rejection_sample.py --tasks data/tasks.jsonl \
          --model bielik-krypto --n 8 --out data/rs_pass.jsonl \
          --stats data/rs_stats.tsv
      - dolej rs_pass.jsonl do zbioru (wraz ze starymi lekcjami),
        trenuj nowa runde, powtorz test.
 Zasada: kazda runda ma sie opierac na tym, co test potwierdzil.

---------------------------------------------------------------------
 6. UCZCIWE GRANICE
---------------------------------------------------------------------
 * "Samodzielne myslenie" modelu 11B ma sufit. Poprawi sie w zadaniach
   z testami (Python, wektory BIP/RFC), mniej w otwartym projektowaniu.
 * Pewna znajomosc API daje RAG, nie trening. Trening daje wzorce,
   styl i nawyk sprawdzania.
 * Etap C jest tak dobry jak testy. Slabe testy (np. "dziala bez
   bledu") promuja slabe rozwiazania. Testy pisz z publicznych
   wektorow i przypadkow brzegowych, nie z odpowiedzi samego modelu.
 * Nie ma gwarancji "bezbledności". Jest petla, ktora zmniejsza liczbe
   bledow z kazda runda - i mierzysz to liczbami (plik 07).
 * Kod z lekcji i modelu uruchamiaj w WSL, bez sekretow; skrypty
   czyszcza srodowisko, ale nie blokuja sieci.
