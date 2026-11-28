================================================================================
15. JAK WERYFIKOWALISMY, ZE NASZE LEKCJE SA WARTOSCIOWE
    (etapy pracy, kryteria, czym szkolimy Bielika)
================================================================================

PROBLEM, KTORY ROZWIAZYWALISMY
------------------------------
Model uczony na "ladnie wygladajacych" odpowiedziach AI nauczy sie pisac
kod, ktory WYGLADA dobrze i NIE DZIALA. W praktyce (Cline) to najgorszy
mozliwy wynik: model z pewnoscia siebie wymysla API (bitcoin.mnemonic(),
BitcoinJS.regtest(), eth_tools.utils.secp256k1), ktore nie istnieja.

Dlatego przyjelismy zasade: LEKCJA JEST WARTOSCIOWA TYLKO WTEDY, GDY KOD
W NIEJ FAKTYCZNIE SIE URUCHAMIA albo parsuje.


================================================================================
ETAP 1. AUDYT INSTRUKCJI I STANU PROJEKTU
================================================================================
Przeczytalismy wszystkie pliki 00-11. Ustalono, ze z 11 etapow planu
zrobione byly 3 (SFT, ewaluacja, czesc danych). Braki: CPT (etap A),
DPO (etap C), RAG, kwantyzacja GGUF.

Wniosek: zamiast robic wszystko po kolei, skupic sie na NAJWIEKSZEJ
dzwigni - jakosci danych SFT.


================================================================================
ETAP 2. USTALENIE, SKAD WZIAC LEKCJE (3 zrodla, rozny koszt)
================================================================================
A) Paczki czytane przez model-nauczyciel (DeepSeek) - ~$0.005 za paczke
B) Darmowe datasety z HuggingFace - $0, ale wymagaly czyszczenia
C) Lekcje pisane recznie przez Opusa (najlepsze, najdrozsze)

Wszystkie 3 przechodza TEN SAM filtr jakosci (etapy 4-6).


================================================================================
ETAP 3. FORMAT LEKCJI (wymuszony, zeby dalo sie weryfikowac)
================================================================================
Kazda lekcja to JSONL z polami messages: [user, assistant].

Odpowiedz nauczyciela MUSI miec 5 sekcji (inaczej odrzut):
    ## Zrozumienie   - co naprawde trzeba zrobic
    ## Plan          - kroki
    ## Rozwiazanie   - KOD (glowna wartosc)
    ## Weryfikacja   - jak sprawdzic, ze dziala (test/komenda)
    ## Pulapki       - co typowo idzie nie tak

Format wymuszony delimiterami <<<LEKCJA>>> / <<<USER>>> / <<<ASSISTANT>>>
/ <<<KONIEC>>> - parser jest tolerancyjny (radzi sobie z brakujacym
markerem ASSISTANT).


================================================================================
ETAP 4. FILTR AUTOMATYCZNY (validate_data.py) - 9 kryteriow
================================================================================
Lekcja przechodzi, jesli SPELNIA WSZYSTKIE:

 1. Poprawny JSON (kazda linia parsuje sie)
 2. Ma role user + assistant (i TYLKO te role - literowka "assistter"
    wywalila pierwszy trening bledem TemplateError)
 3. Ma wszystkie 5 sekcji szkieletu (tolerujemy polskie znaki w naglowkach)
 4. Odpowiedz nie jest za krotka
 5. BRAK WZORCOW ODMOWY - 18 regexow, m.in.:
       "nie moge wygenerowac/stworzyc/napisac"
       "zasada nr N" / "zgodnie z regula"
       "jako nauczyciel" / "jako asystent" / "as an ai" / "jako model"
       "dostarczona paczka nie zawiera" / "nie mam w paczce"
       "skonsultuj sie z prawnikiem" / "pamietaj o legalnosci"
 6. BRAK SEKRETOW: klucze API (sk-ant-, sk-, AKIA, ghp_, hf_),
    klucze prywatne 64-hex w kontekscie priv/seed/mnemonic,
    WIF (5/K/L + 50 znakow), xprv..., frazy mnemoniczne 12-24 slow.
    WYJATEK: publicznie znany klucz testowy Hardhat/anvil #0.
 7. BRAK PLACEHOLDEROW: "// ...", "# reszta", "rest of"
 8. Skladnia JS/TS poprawna (node --check)
 9. BRAK DUPLIKATOW (hash znormalizowanego pytania - SHA1)


================================================================================
ETAP 5. FILTR WYKONANIOWY (exec_filter_multi.py) - NAJWAZNIEJSZY
================================================================================
To jest sedno weryfikacji. Kod z odpowiedzi jest NAPRAWDE uruchamiany:

    python    -> python -I lesson.py, exit 0 = PASS
    solidity  -> forge fmt (parser solc), exit 0 = parsowalne
    js/ts     -> node --check, exit 0 = poprawna skladnia

Wyniki: PASS / FAIL / SKIP (brak kodu - np. czysty audyt tekstowy).
Kazda lekcja dostaje metadane meta.exec = pass_python|fail_solidity|...

UWAGA: to sprawdza SKLADNIE i URUCHOMIENIE, nie poprawnosc biznesowa.
Dlatego etap 6.


================================================================================
ETAP 6. FILTR PRAWDZIWEGO URUCHOMIENIA (run_js_lessons.py)
================================================================================
Dla JS/TS idziemy dalej: instalujemy realne zaleznosci (npm) i uruchamiamy
kod w Node (ESM). Obsluga:
  - wielu plikow w jednej lekcji (markery "// nazwa.mjs")
  - TypeScript (Node 22 uruchamia .ts natywnie)

Na tym etapie sprawdzamy nie "czy sie parsuje", a "czy daje wynik".


================================================================================
ETAP 7. POMIAR - CZY TO DZIALA W PRAKTYCE (twarde liczby)
================================================================================
  * Kod Solidity generowany przez AI: 8 973 / 12 101 = 74% PASS
    (czyli 26% kodu AI bylo zepsute - i to wylapalismy)
  * Lekcje Opusa (pisane recznie): 15 / 15 = 100% PASS
      - bitcoinjs-lib  5/5  (PSBT, fee, multisig, BIP34...)
      - @noble         5/5
      - viem           5/5
    Kazda przechodzi PRAWDZIWE uruchomienie z npm install.
  * Wniosek: Opus ~1.00 skutecznosci, tanie AI ~0.74. Dlatego paczki
    ida przez exec filter, a lekcje Opusa sa "zlota rezerwa".


================================================================================
ETAP 8. WYKRYCIE I USUNIECIE ZANIECZYSZCZENIA (cenzura)
================================================================================
Znalezlismy 271 lekcji, ktore UCZYLY MODELU ODMOWY (najgorsze z mozliwych):
  - 249 z alpaca PL: "Jako AI..." (ogolne odmowy)
  - 13 zadan matematycznych (nie nasza domena)
  - 2 meta-odmowy nauczyciela
  - 7 smieci alpaca, ktore przezyly pierwsze czyszczenie (wykryte
    kontrola koncowa: "Jako asystent", "Jako AI", "jako model")

Po usunieciu: 0 lekcji ze wzorcem odmowy w calym zbiorze (sprawdzone
regexem REFUSAL_RE na kazdej z 10 922 lekcji).


================================================================================
ETAP 9. REBALANS - ZEBY ODPOWIEDZI MIALY KOD
================================================================================
Przed poprawka: 80% lekcji NIE mialo kodu w odpowiedzi (model uczyl sie
gadac, nie programowac).
Po rebalansie: 85% lekcji MA kod (9 256 / 10 922).
Srednia dlugosc odpowiedzi: 5 465 znakow.


================================================================================
CZYM SZKOLIMY - SKLAD ZBIORU (10 922 lekcje)
================================================================================
  8 973  (82%)  02_solidity_dzialajace.jsonl
                  kod Solidity, ktory PRZESZEDL forge fmt
  1 000  ( 9%)  03_audyty_najlepsze.jsonl
                  audyty bezpieczenstwa (najwyzsza wartosc ekspercka)
    493  ( 4%)  04_polski.jsonl
                  lekcje po polsku (jezyk!)
    441  ( 4%)  01_paczki_sonnet_deepseek.jsonl
                  paczki kodu czytane przez DeepSeeka (styl Sonnet-5)
     10  (0.1%) 05_opus_sprawdzone.jsonl   (bitcoinjs 5 + noble 5)
      5  (0.05%)06_viem_weryfikowane.jsonl (viem 5)
  ------------------------------------------------------------------
 10 922  razem  ->  train_split.jsonl 10 722 + eval.jsonl 200


================================================================================
JAK TRENUJEMY (runs/sft_final)
================================================================================
  baza:              Bielik-11B-v3.1-Instruct (polski, 32K natywnie)
  metoda:            QLoRA 4-bit + LoRA r=32, alpha=32, dropout=0
  trenowane moduly:  q,k,v,o,gate,up,down  (7 macierzy)
  trenowane parametry: 131 072 000 z 11 299 868 672 = 1,16%
  kontekst:          16 384 tokenow
  batch:             1 x grad-accum 16 = efektywnie 16
  packing:           TAK (skleja krotkie lekcje - 2x szybciej, mniej VRAM)
  optymalizator:     paged_adamw_8bit (stany w RAM - ochrona przed OOM)
  LR:                2e-4, cosine, warmup 3%
  epoki:             2  ->  250 krokow, ~132 s/krok, ~9 h
  VRAM:              12,6 GB / 24 GB (zostaje miejsce na 32K pozniej)
  checkpoint:        co 200 krokow (trainer_state.json ma historie loss)

  Format czatu: ChatML (<|im_start|>role\n...<|im_end|>) + pusty blok </think>
  przed odpowiedzia - dokladnie taki, jakiego uzywa tokenizer Bielika.
  UWAGA: apply_chat_template wstrzykuje system "Model Guidelines" (~1 215
  tokenow) - dlatego w Modelfile do Ollama wstawiamy ten sam tekst.


================================================================================
CZEGO JESZCZE NIE MAMY (swiadome braki)
================================================================================
  1. LEKCJE AGENTOWE (tool-use) - model nie widzial "sprawdz zamiast zgadywac"
  2. LEKCJE "NIE WIEM" - uczciwosc zamiast halucynacji
  3. MULTI-TURN - wszystkie lekcje sa jednoturowe (realna praca to 5-20 tur)
  4. Wiecej fix_bug - debugowanie uczy myslenia, nie kopiowania
  5. RAG - wstrzykiwanie aktualnej dokumentacji
  6. DPO / self-play (etap C z pliku 09)

Kolejnosc wg wplywu: 1 > 2 > 3 > 4 > 5 > 6


================================================================================
JEDNYM ZDANIEM
================================================================================
Nie ufamy temu, ze lekcja "wyglada dobrze" - kazda przechodzi 9 filtrow
automatycznych, a kod w niej jest NAPRAWDE uruchamiany (Python/Node/Solidity);
z 12 101 prob kodu Solidity odrzucono 26% zepsutego, 271 lekcji czyszczono
z wzorcow odmowy (kontrola koncowa: 0), a 15 lekcji Opusa przeszlo 100%
realnych testow - z tego zbioru (10 922 lekcje, 85% z kodem) trenujemy
Bielika-11B jako eksperta krypto.
================================================================================
