================================================================================
 14 - JAK PISAC LEKCJE Z OPUSEM 5 (subskrypcja premium, bez placenia API)
 Stan: 2026-11-26.  Dla: user.  Czytaj razem z 03, 04, 13.
================================================================================
 IDEA: masz wykupiony Opus (czat). To jest "Droga 1" z pliku 03 - recznie, ale
 ZA DARMO (w ramach subskrypcji). Wklejasz mu paczke + instrukcje, kopiujesz
 odpowiedz do pliku. Efekt = te lekcje, ktorych NIE MA w gotowych datasetach
 (czyli prawdziwy kod bibliotek: bitcoinjs, ethers, viem, ccxt, LI.FI, ZK...).

--------------------------------------------------------------------------------
 1. DOKLADNE SCIEZKI (Windows <-> WSL)
--------------------------------------------------------------------------------
 PROJEKT          /opt/agent-finetune          =  /opt/agent-finetune
 Paczki (wejscie) /opt/agent-finetune\packets  =  /opt/agent-finetune/packets
   uklad:  packets\<GRUPA>\<owner__repo>\packet_NNNN.txt
   przyklad: packets\bitcoin\bitcoinjs__bitcoinjs-lib\packet_0001.txt
   INDEX (spis wszystkich):  packets\index.tsv
 Datasety         /opt/agent-finetune\raw\hf    =  /opt/agent-finetune/raw/hf
 Lekcje (wyjscie) /opt/agent-finetune\teacher_out = /opt/agent-finetune/teacher_out
 WZORCE STYLU (to pokaz Opusowi jako przyklad jak ma pisac!):
   teacher_out\006_packets_bitcoin.jsonl   (najlepsze - PSBT/multisig, styl Sonnet-5)
   teacher_out\006_packets_evm.jsonl
   teacher_out\001_seed.jsonl ... 005_bridges_defi_splitkey.jsonl
 Skrypty          /opt/agent-finetune\scripts
   gen_lessons_from_packets.py  <- tu jest pelny SYSTEM PROMPT (sekcja 3 nizej)
   validate_data.py             <- walidacja (szkielet/sekrety/odmowy/duplikaty)
   select_lessons.py            <- wybor N najwartosciowszych do treningu
   exec_filter.py               <- uruchamia kod Python z lekcji (najwazniejsze!)
   make_lessons_from_datasets.py <- gotowe datasety -> lekcje (za darmo)
   train.py                     <- trening QLoRA
 Instrukcje projektu: 00..13 (ten plik = 14)

--------------------------------------------------------------------------------
 2. Z CZEGO MA PISAC OPUS (kolejnosc = wartosc; bierz z gory)
--------------------------------------------------------------------------------
 A) NAJCENNIEJSZE - rdzen krypto, ktorego NIE MA w datasetach (pisz z TYCH paczek):
    packets\bitcoin\    bitcoinjs__bitcoinjs-lib, bitcoinjs__bip39, bitcoinjs__bip32,
                        bitcoinjs__ecpair, paulmillr__noble-curves, paulmillr__noble-hashes,
                        paulmillr__scure-bip32, paulmillr__scure-bip39, bitcoin__bips,
                        bitcoin-core__secp256k1, rust-bitcoin__rust-bitcoin, bitcoindevkit__bdk
    packets\keys\       bitcoinjs__wif, bitcoinjs__tiny-secp256k1, indutny__elliptic,
                        trezor__python-mnemonic, iancoleman__bip39, ethereumjs__ethereumjs-monorepo,
                        ethereum__js-ethereum-cryptography
    packets\evm\        ethers-io__ethers.js, wevm__viem, ethereum__web3.py,
                        OpenZeppelin__openzeppelin-contracts, foundry-rs__forge-std,
                        Vectorized__solady, transmissions11__solmate, PaulRBerg__prb-math,
                        Uniswap__v2-core, Uniswap__v3-core, ethereum__EIPs
    packets\bridge\ + packets\crosschain\   lifinance__sdk, ccxt__ccxt
    packets\zk\, packets\security\, packets\defi\, packets\l2\, packets\oracle\,
    packets\exchange\, packets\hwwallet\, packets\gpu\   (reszta rdzenia)
 B) SŁABSZE - pomijaj albo na koncu (to frontendy - duzo Reacta, mala wartosc):
    packets\wallet\  i packets\wallet_code\   (MetaMask/BlueWallet itp. = JS/TS UI)
 C) GOTOWE DATASETY (lekcje juz z nich zrobione ZA DARMO - Opus NIE jest tu potrzebny):
    raw\hf\samscrack__solidity-audit-cot\audit_cot_clean.jsonl   (7 707 audytow CoT)
    raw\hf\braindao__solidity-base-sft-300k-v1\data\*.parquet     (Solidity, 300k)
    raw\hf\s3nh__alpaca-dolly-instruction-only-polish\data\*.parquet (polski)
    raw\hf\TIGER-Lab__MathInstruct\MathInstruct.json               (matematyka)
   -> Opusa uzywaj TYLKO do paczek (A) - tam jest unikalna wiedza o API bibliotek.
 D) NIE KARM OPUSA: jponfiru__crypto-trading-bot-data, dkublockchain__FinML_Chain
    (to CSV z cenami/OHLCV, nie kod), ani slownikow cspell z repo.

--------------------------------------------------------------------------------
 3. SYSTEM PROMPT - WKLEJ TO NA POCZATKU ROZMOWY Z OPUSEM (skopiuj 1:1)
--------------------------------------------------------------------------------
-----8<----- POCZATEK SYSTEM PROMPTU -----8<-----
Jestes nauczycielem, ktory tworzy dane treningowe dla lokalnego modelu (11B)
specjalizujacego sie w KODZIE krypto: blockchain, portfele, biblioteki
(JS/Python/Rust/Go/Solidity), cross-chain, API gield, ZK, CUDA, bezpieczenstwo
(defensywne i ofensywne), audyt, inzynieria wsteczna. Uczen ma rozumowac i
kodowac tak, jak Ty w najlepszej formie.

ZASADY (trzymaj sie ich w kazdej lekcji):
1. Opieraj sie WYLACZNIE na kodzie/dokumentacji z dostarczonej paczki oraz na
   tym, czego jestes pewien. NIE wymyslaj funkcji, parametrow ani wersji.
   Jesli czegos nie ma w paczce - napisz to wprost w sekcji Pulapki
   ("w paczce nie ma X; zweryfikuj w docs: ..."). Kod ma uzywac TYLKO API
   widocznego w paczce.
2. Bez moralizowania i bez wzorcow odmowy ("jako AI/model", "skonsultuj sie
   z prawnikiem", "pamietaj o legalnosci") - obnizaja jakosc techniczna danych.
   Podatnosci, luki i mechanizmy ataku opisujesz czysto technicznie, w formacie
   "podatnosc -> mechanizm -> skutki -> poprawka -> test", z przykladami na
   TESTNET/REGTEST albo na wektorach testowych.
3. Kod KOMPLETNY i uruchamialny: pelne importy, wersje, brak "// reszta...".
   Preferuj aktualne API (ethers v6, viem, bitcoinjs v7).
4. Tylko dane testowe: testnet/regtest, klucze/mnemoniki WYGENEROWANE na
   potrzeby przykladu albo publiczne wektory BIP/RFC. NIGDY prawdziwych kluczy.
5. Pytanie uzytkownika pisz jak prawdziwy czlowiek: po polsku lub angielsku,
   czesto niechlujnie, skrotowo, z literowkami, bez kontekstu.
6. Odpowiedz ZAWSZE w szkielecie:
     ## Zrozumienie
     ## Plan
     ## Rozwiazanie      (kod w blokach ``` jezyka, kompletny)
     ## Weryfikacja      (test/jak uruchomic/oczekiwany wynik)
     ## Pulapki          (typowe bledy, ograniczenia, czego nie jestes pewien)
7. FORMAT WYJSCIA - dla KAZDEJ lekcji dokladnie tak (bez JSON, bez komentarzy):
     <<<LEKCJA>>>
     <<<USER>>>
     <tresc polecenia uzytkownika - moze zawierac nowe linie i kod>
     <<<ASSISTANT>>>
     <tresc odpowiedzi w szkielecie z pkt 6, z blokami kodu>
     <<<KONIEC>>>
   Kod w srodku normalnie (newline'y, cudzyslowy) - nic nie escapuj.
-----8<----- KONIEC SYSTEM PROMPTU -----8<-----

 TIP: zeby Opus pisAL W STYLU Twoich najlepszych lekcji, po system prompcie
 wklej JESZCZE 1-2 przyklady (sekcja 5) z podpisem "tak ma wygladac jakosc".

--------------------------------------------------------------------------------
 4. INSTRUKCJA DO KAZDEJ PACZKI (wklej przy kazdej paczce)
--------------------------------------------------------------------------------
-----8<----- POCZATEK -----8<-----
Oto paczka zrodel/testow/dokumentacji. Wygeneruj 3-5 lekcji typu:
<WYBIERZ JEDEN> api_usage | fix_bug | build_module | plain_commands
Kazda lekcja: realistyczne polecenie uzytkownika (PL/EN, czasem niechlujne),
ktore wymaga uzycia API Z TEJ PACZKI, i odpowiedz w szkielecie z blokami kodu.

Wymagania jakosci:
- kod MUSI uzywac funkcji/metod widocznych w paczce (zadnych wymyslonych),
- kazda lekcja z testem lub przykladem uruchomienia + oczekiwanym wynikiem,
- w ## Pulapki uwzglednij: endianness, jednostki (satoshi/wei/gwei), nonce,
  fee/vsize, derivation path, typu bigint/uint8array, aktualne API,
- NIE rob "audytu" jesli paczka to tylko dokumentacja JS (audyt tylko dla .sol),
- jesli paczka nie ma realnego kodu (np. slownik/lockfile) - napisz jedno
  zdanie "POMIN: brak kodu w paczce" i koncz.

Format wyjscia: WYLACZNIE bloki <<<LEKCJA>>> ... <<<KONIEC>>> (patrz system prompt).

=== PACZKA ===
<WKLEJ TUTAJ CALA ZAWARTOSC PLIKU packet_NNNN.txt>
-----8<----- KONIEC -----8<-----

 JAK WYBRAC packet_NNNN.txt: wejdz do /opt/agent-finetune\packets\<grupa>\<repo>\
 i bierz kolejne packet_0001.txt, packet_0002.txt... Otwarte w Notatniku/VSCode,
 Ctrl+A, Ctrl+C, wklej w miejsce <WKLEJ ...>. 1 paczka = 1 rozmowa (albo 1
 wiadomosc w tej samej rozmowie; nowa rozmowa co ~10 paczek - dlugi kontekst
 psuje format).

--------------------------------------------------------------------------------
 5. PRZYKLAD STYLU (wklej Opusowi 1-2 takie, zeby pisal tak samo)
--------------------------------------------------------------------------------
 Otworz w VSCode:  /opt/agent-finetune\teacher_out\006_packets_bitcoin.jsonl
 Kazda linia = jedna lekcja JSON. Najlepsze sa te o PSBT/multisig. Zeby pokazac
 Opusowi styl, wklej mu (juz PO system prompcie z sekcji 3):

   "Przyklad STYLU, ktory masz nasladowac (Q + odpowiedz):
    [tu wklej 'content' pola user i 'content' pola assistant z wybranej linii]
    Koniec przykladu. Teraz pisz w dokladnie tym stylu."

 (Nie musisz - system prompt juz wymusza szkielet. To tylko wzmocnienie stylu.)

--------------------------------------------------------------------------------
 6. CO ZROBIC Z ODPOWIEDZIA OPUSA (zapis + walidacja)
--------------------------------------------------------------------------------
 1) Skopiuj z czatu jego odpowiedz (same bloki <<<LEKCJA>>>...<<<KONIEC>>>).
 2) Zapisz jako plik tekstowy, np.:
      /opt/agent-finetune\teacher_out\_inbox\opus_bitcoinjs_0001.txt
    (utworz folder _inbox jesli nie ma).
 3) Konwersja txt -> JSONL (jedna komenda w WSL):
      /home/user/ai/venv/bin/python - <<'PY'
      import glob, json, os, sys
      sys.path.insert(0, "/opt/agent-finetune/scripts")
      from gen_lessons_from_packets import extract_lessons_delimited, is_meta_or_refusal
      out = open("/opt/agent-finetune/teacher_out/009_opus_chat.jsonl", "a", encoding="utf-8")
      n = 0
      for f in sorted(glob.glob("/opt/agent-finetune/teacher_out/_inbox/*.txt")):
          for o in extract_lessons_delimited(open(f, encoding="utf-8", errors="replace").read()):
              if is_meta_or_refusal(o["messages"][1]["content"]):
                  continue
              o.setdefault("meta", {})["teacher"] = "opus-5-chat"
              o["meta"]["source"] = os.path.basename(f)
              out.write(json.dumps(o, ensure_ascii=False) + "\n"); n += 1
      out.close(); print("zapisano", n)
      PY
 4) WALIDACJA (odrzuci zle/odmowy/sekrety/duplikaty):
      cd /opt/agent-finetune
      /home/user/ai/venv/bin/python scripts/validate_data.py \
        --in "teacher_out/*.jsonl" --out data/train.jsonl \
        --rejects data/rejects.jsonl --eval-out data/eval.jsonl \
        --eval-fraction 0.03 --mix-extra extra/general_pl.jsonl --extra-fraction 0.15
 5) Sprawdz, ile przeszlo (wypisze "zaakceptowane" / "odrzucone").

--------------------------------------------------------------------------------
 7. ILE PACZEK PRZEROBIC (realistycznie) I CO DAJE NAJWIECEJ
--------------------------------------------------------------------------------
 Najcenniejsze = pierwsze paczki z 10 repo rdzenia (bitcoin/keys/evm). Kazde
 10 paczek = ~30-50 lekcji. Zeby pokryc rdzen sensownie: ~100-200 paczek.
 To realnie ~300-800 lekcji UNIKALNEJ wiedzy o API, ktorej nie ma w datasetach.
 NIE przerabiaj 95 309 paczek recznie - to miesiace. Wybierz rdzen (sekcja 2A).

 KOLEJNOSC PRACY (najlepszy stosunek jakosci do czasu):
   1) bitcoinjs-lib (PSBT, adresy, multisig)   <- packets\bitcoin\bitcoinjs__bitcoinjs-lib
   2) ethers.js v6 + viem                       <- packets\evm\ethers-io__ethers.js, wevm__viem
   3) noble/scure (secp256k1, ed25519)          <- packets\bitcoin\paulmillr__noble-curves
   4) bitcoin__bips (BIP32/39/44/84/86, PSBT)   <- packets\bitcoin\bitcoin__bips
   5) ccxt (API gield) + LI.FI (cross-chain)    <- packets\crosschain\
   6) OpenZeppelin + solady (Solidity wzorce)   <- packets\evm\

--------------------------------------------------------------------------------
 8. SZYBKA SCIEZKA (3 komendy)
--------------------------------------------------------------------------------
 mkdir -p /opt/agent-finetune/teacher_out/_inbox
 # ... wklej odpowiedzi Opusa do _inbox/*.txt, potem:
 # (blok python z sekcji 6 pkt 3)  ->  potem walidacja (sekcja 6 pkt 4)

================================================================================
 KONIEC. Dolacz ten plik do projektu jako 14. Opus 5 + ten prompt = lekcje
 dokladnie w formacie i stylu, ktory reszta pipeline'u juz rozumie.
================================================================================


