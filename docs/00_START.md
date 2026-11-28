=====================================================================
 PROJEKT: "MISTRZ KRYPTO-KODU" - douczanie Bielika 11B na RTX 4090
=====================================================================
Sprzet:   RTX 4090 (24 GB VRAM), 40 GB RAM (WSL), 32 watki, Windows
Baza:     speakleash/Bielik-11B-v3.0-Instruct  (Apache 2.0, rozumie polski)
Metoda:   QLoRA (Unsloth) + dane generowane przez "nauczyciela" (Claude)
Cel:      lokalny model, ktory (1) dobrze rozumie Twoje polecenia po
          polsku i angielsku, (2) pisze dzialajacy kod krypto: od budowy
          blockchaina, przez kazda biblioteke portfela, po cross-chain,
          (3) rozumuje krok po kroku tak jak nauczyciel.

---------------------------------------------------------------------
 SPIS PLIKOW - czytaj i rob po kolei
---------------------------------------------------------------------
 00_START_TUTAJ.txt                 ten plik: mapa i uczciwe oczekiwania
 01_INSTALACJA.txt                  WSL2, CUDA, Python, Unsloth, HF login
 02_CO_POBIERAC.txt                 repozytoria, dokumentacja, datasety
 03_NAUCZYCIEL_PROMPTY.txt          gotowe prompty dla Claude (nauczyciel)
 04_GENEROWANIE_DANYCH.txt          jak z surowego kodu zrobic dane (JSONL)
 05_TRENING.txt                     QLoRA krok po kroku
 06_KWANTYZACJA_URUCHOMIENIE.txt    GGUF, Ollama, Cline
 07_TESTY_ITERACJA.txt              jak mierzyc postep i poprawiac model
 scripts\                           skrypty (.py/.sh) - uzywane w krokach

---------------------------------------------------------------------
 ZARYS PROCESU (7 krokow)
---------------------------------------------------------------------
 1. Instalacja srodowiska (WSL2 + CUDA + Unsloth)            -> plik 01
 2. Pobranie surowego kodu i dokumentacji (git clone)         -> plik 02
 3. Pociecie kodu na "paczki" dla nauczyciela                 -> plik 04
 4. Nauczyciel (Claude) robi z paczek lekcje (pytanie +       -> pliki 03,04
    rozumowanie + dzialajacy kod)
 5. Walidacja: kod musi sie skompilowac/uruchomic, bez        -> plik 04
    sekretow, bez duplikatow
 6. Trening QLoRA na Bieliku                                  -> plik 05
 7. Test -> zbierz bledy -> dolej danych -> trenuj ponownie   -> plik 07
    (powtarzaj; tu powstaje "mistrz")

---------------------------------------------------------------------
 UCZCIWE OCZEKIWANIA (zeby sie nie rozczarowac)
---------------------------------------------------------------------
 * Model 11B nie bedzie rownal sie Claude'owi w ogolnej inteligencji.
   Ale w jednej waskiej dziedzinie (krypto-kod) moze byc bardzo dobry,
   bo cala jego pojemnosc idzie w jedno.
 * Douczanie wszczepia WZORCE i STYL ROZUMOWANIA, a nie pamiec o kazdej
   linijce kodu. Dokladne API (nazwy funkcji, wersje) model bedzie
   czasem mylil. Dlatego w pliku 07 jest sekcja o RAG: model + aktualna
   dokumentacja wklejana w kontekst = najwiekszy skok jakosci.
 * "Bezblednie" nie istnieje - ani u mnie, ani u niego. Jedyny sposob
   na pewny kod to TESTY. Caly pipeline opiera sie na zasadzie:
   do treningu trafia tylko kod, ktory przeszedl uruchomienie/testy.
 * Jakosc danych > ilosc. 3-5 tys. swietnych lekcji bije 100 tys.
   przecietnych. Zacznij od 300 i dopiero skaluj.
 * Kod portfeli i kluczy: ZAWSZE testuj na testnecie / regtest, nigdy
   nie wklejaj prawdziwych kluczy, seedow ani mnemoników do danych
   treningowych, promptow ani czatu. Kod wygenerowany przez model
   (takze przeze mnie) przejrzyj zanim dotknie prawdziwych srodkow.

---------------------------------------------------------------------
 CO TA DOKUMENTACJA OBEJMUJE (zakres "calego krypto od strony kodu")
---------------------------------------------------------------------
 Warstwa protokolu:   budowa blockchaina od zera (bloki, hash, PoW/PoS,
                      mempool, UTXO vs konta, siec P2P, konsensus),
                      Bitcoin Core, Ethereum (go-ethereum, EVM),
                      Solana, Cosmos, Lightning
 Kryptografia:        secp256k1, ed25519, ECDSA/Schnorr, BIP32/39/44/84/86,
                      HD wallets, PSBT, multisig, taproot, hashing
 Portfele/biblioteki: bitcoinjs-lib, ethers v6, viem, noble/scure,
                      web3.py, solana web3.js, bdk, rust-bitcoin
 Smart kontrakty:     Solidity, Vyper, Foundry/Hardhat, OpenZeppelin,
                      wzorce DeFi (AMM, lending), Anchor (Solana)
 Cross-chain/gieldy:  mosty (LI.FI SDK, wzorce lock-mint, light clients),
                      CCXT (API gield), indeksowanie on-chain
 Bezpieczenstwo:      typowe podatnosci kontraktow i portfeli (reentrancy,
                      overflow, zle RNG, nonce reuse, replay) - uczone
                      po to, zeby model pisal kod odporny, i audytowal
 GPU/CUDA/Python:     rownolegle przetwarzanie, batch-weryfikacja
                      podpisow, narzedzia analityczne

---------------------------------------------------------------------
 STRUKTURA FOLDERU (utworzy sie w trakcie)
---------------------------------------------------------------------
 /opt/agent-finetune\
   models\            (juz istnieje) - tu trzymaj wagi/GGUF
   raw\               sklonowane repozytoria i dokumentacja (plik 02)
   packets\           paczki dla nauczyciela (plik 04)
   teacher_out\       odpowiedzi nauczyciela (surowe JSONL)
   data\              dane po walidacji (train.jsonl, eval.jsonl)
   runs\              wyniki treningu / adaptery LoRA
   scripts\           skrypty z tego poradnika
