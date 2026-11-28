=====================================================================
 04 - GENEROWANIE I WALIDACJA DANYCH (JSONL)
=====================================================================
Cel: z surowych repozytoriow zrobic plik data\train.jsonl, w ktorym
KAZDA lekcja jest poprawna, sprawdzona i zgodna ze szkieletem.

---------------------------------------------------------------------
 KROK 1. Struktura folderow (WSL)
---------------------------------------------------------------------
   mkdir -p /opt/agent-finetune/{raw,packets,teacher_out,data,runs}
 (repozytoria z kroku 02 leza w ~/ai/raw - szybki dysk linuksowy;
  paczki i dane zapisuj na /mnt/d, zeby przetrwaly)

---------------------------------------------------------------------
 KROK 2. Paczki dla nauczyciela
---------------------------------------------------------------------
 Nauczyciel nie dostaje calego repo naraz (rozmywa sie). Dostaje
 "paczki" po 8-15 tys. tokenow: moduly zrodlowe + ich testy +
 fragmenty README/docs. Skrypt to robi:

   source ~/ai/venv/bin/activate
   python /opt/agent-finetune/scripts/make_packets.py \
        --raw ~/ai/raw --out /opt/agent-finetune/packets \
        --max-chars 36000

 Wynik: packets\<grupa>\<repo>\packet_0001.txt ... plus
 packets\index.tsv (lista z hashem commita - wpiszesz go w "source").
 Skrypt pomija pliki binarne, node_modules, lockfile, vendor, dane,
 pliki > 200 KB. Nastepnie sortuje: testy blisko kodu, ktory testuja.

 Priorytet paczek (od najwazniejszych): bitcoinjs-lib, ethers.js,
 noble/scure, viem, web3.py, ccxt (wybrane gieldy), lifinance/sdk,
 OpenZeppelin, Foundry testy, Uniswap v2, Anchor, rust-bitcoin.
 Reszta (go-ethereum, Bitcoin Core) - fragmenty o protokole.

---------------------------------------------------------------------
 KROK 3. Faza "zalazek" (najpierw 300 lekcji, nie 30 000!)
---------------------------------------------------------------------
 Zrob najpierw ZALAZEK - ok. 300 najlepszych lekcji, mieszanka
 typow z pliku 03 (czesc C). To sluzy do:
   (a) sprawdzenia formatu i jakosci zanim wydasz czas/pieniadze,
   (b) pierwszego treningu probnego (plik 05) - widac, czy idzie
       w dobra strone,
   (c) wzorca "few-shot" dla pozostalych sesji nauczyciela: wklej
       2-3 najlepsze lekcje do promptu ("tak ma wygladac jakosc").
 Dopiero po pozytywnym tescie skaluj do 3000-5000.

---------------------------------------------------------------------
 KROK 4. Generowanie (wybierz droge z pliku 03, czesc D)
---------------------------------------------------------------------
   Droga API:
     export ANTHROPIC_API_KEY=...        # w sesji, nie w pliku
     python scripts/gen_data.py --packets packets --out teacher_out \
        --model <nazwa_modelu> --task api_usage --limit 20
 Nazwy modeli sprawdz w dokumentacji API (zmieniaja sie).
 Parametr --task: api_usage | build_module | fix_bug | audit |
 crosschain | plain_commands (odpowiada typom z pliku 03).
 Skrypt jest wznawialny (pomija paczki juz zrobione).

---------------------------------------------------------------------
 KROK 5. WALIDACJA (obowiazkowa - tu powstaje jakosc)
---------------------------------------------------------------------
   python scripts/validate_data.py \
        --in "teacher_out/*.jsonl" --out data/train.jsonl \
        --rejects data/rejects.jsonl --eval-out data/eval.jsonl \
        --eval-fraction 0.03
 Sprawdza i odrzuca:
   * niepoprawny JSON / brak roli user+assistant / pusta tresc
   * brak szkieletu (## Zrozumienie ... ## Pulapki)
   * bloki ```python  -> kompilacja ast.parse
   * bloki ```js/ts   -> sprawdzenie skladni (node --check; TS pomijany
                         jesli brak narzedzia)
   * bloki ```json    -> json.loads
   * ODMOWY i morały nauczyciela ("nie moge pomoc", "as an AI",
     pouczanie) - to smieci treningowe, nie wartosc
   * SEKRETY: ciagi wygladajace jak klucz prywatny (64 hex), WIF,
     mnemonik BIP39 12/24 slow z prawdziwej listy poza wektorami
     testowymi, klucze API. Do danych nie moga wejsc.
   * duplikaty i bliskie duplikaty (hash znormalizowanego pytania)
   * za krotkie odpowiedzi (<400 znakow) i za dlugie (>24000)
 Zostaje 3% najlepszych jako eval.jsonl (NIE trenujesz na nich -
 sluza do mierzenia postepu, plik 07).

 WALIDACJA WYKONANIEM (najwazniejszy upgrade jakosci):
   Sama skladnia nie wystarcza. Dla lekcji z kodem + testem:
   uruchom testy w piaskownicy i zachowaj TYLKO te, ktore przechodza.
   Pelna recepta:
     - Python: venv + pytest w katalogu tymczasowym, limit czasu 60 s
     - JS/TS: npm install w katalogu tymczasowym + node/vitest
     - Solidity: forge test (Foundry) w katalogu tymczasowym
   Uruchamiaj w WSL w osobnym katalogu, NIGDY na srodowisku z
   prawdziwymi kluczami/portfelami, najlepiej bez dostepu do sieci
   po instalacji zaleznosci. Zaczynaj od recznego sprawdzania
   probki 30 lekcji; automatyzuj dopiero gdy format sie ustabilizuje.
   (Moge napisac Ci taki wykonawca testow jako kolejny krok - powiedz.)

---------------------------------------------------------------------
 KROK 6. Przeglad reczny probki
---------------------------------------------------------------------
 Otworz 30 losowych lekcji z train.jsonl i oceń:
   - czy Zrozumienie nazywa interpretacje polecenia,
   - czy kod rzeczywiscie uzywa API z paczki,
   - czy nie ma zmyslonych funkcji (sprawdz 5 na dokumentacji),
   - czy jest naturalny polski w pytaniach.
 Jedna zla seria (zly prompt) potrafi zepsuc caly zbior - lepiej
 wyłapac po 30 lekcjach niz po 3000.

---------------------------------------------------------------------
 KROK 7. Mieszanka koncowa (zeby model zachowal jezyk i ogol)
---------------------------------------------------------------------
 Cel proporcji w data\train.jsonl:
   55%  lekcje krypto-kod (typy 1-7 z pliku 03)
   10%  "polecenia po ludzku" (typ 8)
   15%  ogolny kod Python/JS/CUDA (nie-krypto) - bierz z lekcji
        nauczyciela albo z otwartych zbiorow
   15%  ogolne instrukcje PL/EN (zeby nie "zapomnial" jezyka):
        polskie zbiory instrukcji ze SpeakLeash / Hugging Face albo
        generuj odpowiedzi samym Bielikiem na rozne pytania
   5%   krotkie rozmowy "na luzie" i dopytywanie (uczy tonu)
 Skrypt: python scripts/validate_data.py ... --mix-extra
 extra/general_pl.jsonl --extra-fraction 0.15
 (wskaz plik z ogolnymi lekcjami; skrypt dolaczy losowo tyle,
 ile potrzeba do proporcji).

---------------------------------------------------------------------
 WIELKOSCI - ile naprawde trzeba
---------------------------------------------------------------------
   Prob: 300 lekcji   -> sprawdza format, ~15-30 min treningu
   Dobry start: 2-3 tys. -> widoczna zmiana stylu i API
   Mocny model: 5-10 tys. wysokiej jakosci lekcji + 2-3 rundy iteracji
 Wiecej niz 10 tys. ma sens dopiero, gdy jakosc jest stabilna.
