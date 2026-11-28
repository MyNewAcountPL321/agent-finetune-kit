================================================================================
18. JAK NAUCZYC MODEL TEGO, CZEGO MU BRAKUJE (6 brakow, konkretnie)
================================================================================
Kazdy brak: co to jest -> dlaczego wazne -> JAK zrobic dane -> ile -> efekt.
Kolejnosc = wg realnego wplywu na zachowanie w Cline.


--------------------------------------------------------------------------------
1. LEKCJE AGENTOWE (tool-use)  [NAJWAZNIEJSZE]
--------------------------------------------------------------------------------
CO: model widzi, ze zamiast zgadywac mozna sprawdzic narzedziem.
DLACZEGO: bez tego myli API (bitcoin.mnemonic(), BitcoinJS.regtest()) z pewnoscia
          siebie. To glowna przyczyna "glupich" odpowiedzi w praktyce.

JAK ZROBIC (format - dziala juz w train.py):
  {"messages": [
     {"role":"system","content":"<prawdziwy prompt Cline>"},
     {"role":"user","content":"<user_input mode=\"act\">...</user_input>"},
     {"role":"assistant","content":"krotkie uzasadnienie","reasoning_content":"thinking",
      "tool_calls":[{"id":"call_x","type":"function",
                     "function":{"name":"run_commands","arguments":"{...}"}}]},
     {"role":"tool","tool_call_id":"call_x","name":"run_commands","content":"<PRAWDZIWY wynik>"},
     ... (petla) ...
     {"role":"assistant","content":"<podsumowanie + czego NIE sprawdzono>"}],
   "tools": [ ... 6 narzedzi Cline ... ]}

  ZASADY, KTORYCH NIE WOLNO ZLAMAC:
   a) kazdy wynik narzedzia jest PRAWDZIWY (nagrany w piaskownicy), nie wymyslony,
   b) reasoning_content PRZED kazdym wywolaniem (model planuje, nie strzela),
   c) ostatnia tura asystenta mowi wprost, czego nie udalo sie sprawdzic,
   d) kolejne wyniki pokazuja STAN PO zmianach (edycja naprawde zastosowana).

ILE: 50-100 lekcji (mamy 11). Roznorodne: sukces, blad, slepy zaulek, poprawka.
EFEKT: najwiekszy ze wszystkich brakow. Zmienia zachowanie, nie tylko wiedze.
JAK SPRAWDZIC: tests/run_ab.py - zadania 01,02,03,10 (A vs B).
KOSZT: Opus + piaskownica. Metoda jest powtarzalna (paczki 02 i 03 to dowod).


--------------------------------------------------------------------------------
2. LEKCJE "NIE WIEM" (uczciwosc)
--------------------------------------------------------------------------------
CO: model mowi "tego nie weryfikowalem" zamiast wymyslac.
DLACZEGO: pojedyncza zmyslona funkcja kosztuje godzine debugowania.

JAK ZROBIC - NAJTANSZA METODA: bierzemy WLASNE halucynacje modelu.
  1. uruchom eval na sft02 (runs/eval_sft02_quick.md) - tam juz sa wymyslone API,
  2. dla kazdego przypadku napisz lekcje:
       user:  "uzyj bitcoin.mnemonic()"
       asystent: "Sprawdzilem paczke bitcoinjs-lib 7.0.5 - nie ma modulu mnemonic
                  (0 trafien w grep). Nie mam pewnosci, skad to API. Dwie opcje:
                  @scure/bip39 (dziala, sprawdzone) albo sprawdz docs.
                  Czego nie weryfikowalem: czy twoja wersja ma fork z mnemonic()."
  3. DRUGA wersja: to samo, ale z realnym wywolaniem narzedzia (grep -> 0 trafien).

  WZORCE do wyuczenia (kazdy jako osobna lekcja):
   - "nie weryfikowalem X" zamiast twierdzenia,
   - "sprawdzilem A i B, nie sprawdzilem C",
   - "to nie zadziala, bo <konkretny powod>" zamiast "sprobuj tego",
   - przy liczbach kryptograficznych: "podaje z pamieci, zweryfikuj wektorem".

ILE: 200-500 lekcji. Tanio (duzo generuje sie z naszych wlasnych bledow).
EFEKT: bardzo duzy. Zabija najczestszy tryb awarii.
JAK SPRAWDZIC: tests/run_ab.py - zadania 08 (RFC 6979) i 10 (wersja viem).
UWAGA: NIE ucz "nie wiem" bez alternatywy. Zawsze: nie wiem + co sprawdzic.


--------------------------------------------------------------------------------
3. MULTI-TURN (rozmowa)
--------------------------------------------------------------------------------
CO: 3-8 tur: doprecyzowanie, poprawka, zmiana wymagan, "czemu nie dziala?".
DLACZEGO: wszystkie 10 922 lekcje sa JEDNOTUROWE. Realna praca to 5-20 tur.
          Model nigdy nie widzial, jak przyjac poprawke ("nie, chodzilo mi o X").

JAK ZROBIC: te same {"messages": [...]}, ale naprzemiennie user/asystent, BEZ tools
  (albo z tools - wtedy jak w punkcie 1). Wazne wzorce:
   a) user poprawia:      "nie, chodzilo mi o testnet" -> model przyjmuje bez placzu,
   b) user myli sie:      model NIE zgadza sie z niescisloscia (to uczy pewnosci),
   c) user zmienia cel:   "a teraz dodaj jeszcze X" -> model nawiazuje do kontekstu,
   d) user mowi "nie dziala": model diagnozuje zamiast pisac od nowa.

ILE: 500+ rozmow (mamy 2). Kazda 4-8 tur.
EFEKT: duzy - bez tego model gubi kontekst po drugiej turze.
JAK SPRAWDZIC: recznie - daj 5 tur i patrz, czy pamieta ustalenia z tury 1.


--------------------------------------------------------------------------------
4. WIECEJ fix_bug (debugowanie)
--------------------------------------------------------------------------------
CO: lekcja = zepsuty kod + OBJAW (prawdziwy blad) + diagnoza + poprawka + test.
DLACZEGO: debugowanie uczy myslenia (hipoteza -> test -> wniosek), a nie kopiowania
          dokumentacji. To najwyzsza wartosc ekspercka.

JAK ZROBIC: schemat "5 sekcji" (ten sam co w 15_...), ale sekcja Rozwiazanie
  zaczyna sie od DIAGNOZY, nie od kodu:
    ## Zrozumienie  - objaw: dokladny komunikat bledu
    ## Plan        - 2-3 hipotezy, ktora sprawdzamy pierwsza i dlaczego
    ## Rozwiazanie - eksperyment rozstrzygajacy + poprawka
    ## Weryfikacja - test, ktory wczesniej padal, teraz przechodzi
    ## Pulapki     - dlaczego oczywista poprawka NIE dziala
  WAZNE: blad musi byc PRAWDZIWY (skopiowany z uruchomienia), nie wymyslony.

ILE: 1 000+ (mamy ~325 o reentrancy, reszta to glownie "napisz kod").
EFEKT: sredni-duzy, ale wolniejszy niz punkt 1.
JAK SPRAWDZIC: daj modelowi niedzialajacy test i patrz, czy diagnozuje.

--------------------------------------------------------------------------------
5. RAG (wstrzykiwanie dokumentacji) - NIE TRENING
--------------------------------------------------------------------------------
CO: przed odpowiedzia wyszukaj fragmenty dokumentacji i wklej do promptu.
DLACZEGO: najtanszy skok jakosci API. Model nie musi PAMIETAC sygnatur - dostaje je.

JAK ZROBIC (skrypt make_rag_index.py z pliku 10, juz opisany):
  1. indeks: ~/ai/raw (docs bibliotek) -> chunk ~800 tokenow + embedding,
  2. zapytanie: top-5 fragmentow -> do system promptu pod "## Dokumentacja",
  3. model dostaje: pytanie + fragmenty + instrukcje "opieraj sie na fragmentach".

ILE: 0 lekcji. Koszt: 0 zl, kilka godzin setupu.
EFEKT: duzy na dokladnosc API, ZERO na zachowanie (nie uczy "sprawdzaj").
UWAGA: RAG i lekcje agentowe to ROZNE rzeczy - RAG daje wiedze, lekcje daja nawyk.

--------------------------------------------------------------------------------
6. DPO / SELF-PLAY (etap C z pliku 09)
--------------------------------------------------------------------------------
CO: model generuje, TESTY decyduja co jest dobre, a model uczy sie z wlasnych prob.
DLACZEGO: SFT uczy "jak wyglada dobra odpowiedz". DPO uczy "ktora z dwoch jest lepsza"
          - to inny, silniejszy sygnal, szczegolnie dla uczciwosci i formatu.

JAK ZROBIC - SELF-PLAY (tanszy, rob to PIERWSZY):
  1. wez 200-500 zadan z testami (mamy 15 lekcji Opusa + 8 973 Solidity + tests/ab_tasks),
  2. model generuje 8 prob na zadanie (temperature 0.8),
  3. filtry: exec_filter_multi.py / run_js_lessons.py / forge test,
  4. PRZESZLY -> lekcje SFT (model uczy sie z wlasnych sukcesow),
  5. NIEPRZESZLE -> material na "rejected" do DPO.

JAK ZROBIC - DPO (po self-play):
   format: {"prompt": ..., "chosen": "<poprawna>", "rejected": "<modelu, bledna>"}
   TRL: DPOTrainer, beta=0.1, lr=5e-6 (NIE 2e-4 - DPO sie psuje przy duzym LR),
        max_length 8192, 1-2 epoki.
   PARY ktore nas interesuja najbardziej:
     chosen:   "sprawdzilem grep - 0 trafien, API nie istnieje"
     rejected: "uzyj bitcoin.mnemonic()" (pewna siebie halucynacja)
   To jest DOSLOWNY trening uczciwosci.

ILE: 2 000-5 000 par.
EFEKT: duzy, ale WYMAGA dzialajacego modelu (najpierw SFT + agent).
KOSZT: prad + czas (self-play to duzo generowania).


================================================================================
TABELA: CO ROZWIAZAC W JAKIEJ KOLEJNOSCI
================================================================================
 #  Brak              Koszt        Czas      Efekt   Kiedy
 1  Agentowe          Opus+piask.  ~2 dni    *****   TERAZ (runda 2 gotowa)
 2  "Nie wiem"        tanie        ~1 dzien  ****    razem z 1 (ten sam format)
 3  Multi-turn        Opus         ~2 dni    ***     po 1-2
 4  fix_bug           Opus         ~3 dni    ***     po 3
 5  RAG               setup        ~1 dzien  ****    ROWNOLEGLE (nie trening)
 6  DPO / self-play   prad         ~3 dni    ***     po 1-2 (wymaga modelu)

NAJWAZNIEJSZE: punkty 1 i 2 to TEN SAM FORMAT danych. Rob je razem.
Roznica miedzy nimi: 1 uczy "sprawdzaj", 2 uczy "mow, czego nie sprawdziles".
Razem daja model, ktory NIE ZMYsLA - i to jest caly sens projektu.


================================================================================
CO MOZNA ZROBIC JUZ TERAZ (bez czekania na trening)
================================================================================
 a) 10 zadan A/B gotowych:  tests/ab_tasks.jsonl + tests/run_ab.py
 b) lekcje "nie wiem" z wlasnych halucynacji: zrodlo = runs/eval_sft02_quick.md
 c) RAG indeks: ~/ai/raw (nie koliduje z treningiem - malo VRAM)
 d) kolejne paczki agentowe u Opusa (metoda powtarzalna)
================================================================================
