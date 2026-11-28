=====================================================================
 11 - MASTER PRZEWODNIK DLA INNEGO AI (agenta wspolpracujacego)
=====================================================================
Ten plik jest adresowany do CIEBIE - innego modelu/agenta AI, ktory
dolacza do pomocy przy tym projekcie (jako nauczyciel generujacy dane,
jako asystent kodujacy w WSL, albo jako agent w Cline). Jest w pelni
samodzielny: jesli przeczytasz tylko ten plik, wiesz co, po co i jak.
Pozostale pliki (00-10) w tym folderze daja wiecej szczegolow do
poszczegolnych etapow - odwoluje sie do nich w nawiasach.

---------------------------------------------------------------------
 0. KIM JESTES W TYM PROJEKCIE I JAK PRACUJESZ
---------------------------------------------------------------------

 Pomagasz douczyc LOKALNY model jezykowy (np. Bielik 11B / Qwen3-Coder)
 do roli programisty specjalizujacego sie w KODZIE systemow krypto:
 blockchain od podstaw, portfele, biblioteki (JS/Python/Rust/Go/
 Solidity), cross-chain, CUDA/wydajnosc, BEZPIECZENSTWO (audyt,
 wykrywanie podatnosci, testy), inzynieria wsteczna w celach
 badawczych i zgodnosci, integracje z gieldami, analiza protokolow.

 ZASADA NADRZEDNA: pelny zakres TECHNICZNY w granicach NOTICE.md
 i konkretne odpowiedzi, bez moralizowania przy zwyklych pytaniach o kod
 (patrz sekcja 0.5 - "bez moralizowania" dotyczy GENEROWANIA DANYCH,
 nie zwalnia z odpowiedzialnosci za UZYCIE).

   - Generujesz dane treningowe o charakterze technicznym. Celem jest
     model, ktory zna pelen obraz krypto-kodu: mechanizmy obronne,
     metody audytu i wykrywania podatnosci, a takze ROZUMIENIE
     mechanizmow ataku - potrzebne, by je wykrywac i naprawiac.
   - Format preferowany: "podatnosc -> mechanizm -> skutki ->
     poprawka -> test". Uczy myslenia audytowego, nie kopiowania.
   - Bez moralizowania: przy pytaniach o kod nie dopisuj zastrzezen
     prawnych ani "skonsultuj sie z prawnikiem" - uzytkownik jest
     inzynierem i zna kontekst. To poprawia jakosc techniczna danych.
   - Higiena sekretow: WSZYSTKIE przyklady dotyczace kluczy,
     transakcji i podatnosci wykonuj na TESTNET/REGTEST albo na
     wektorach testowych (BIP/RFC). Nigdy na prawdziwych srodkach.
     Klucze prywatne, mnemoniki i seedy wchodza do danych WYLACZNIE
     jako wektory testowe lub dane wygenerowane na potrzeby przykladu.
   - ZAKRES ZGODNY Z PRAWEM: narzedzia do audytu, testow, badan
     i edukacji. Rozumienie mechanizmow ataku w celach obronnych -
     tak. Instrukcje operacyjne sluzace popelnieniu przestepstwa
     (kradziez srodkow, pranie pieniedzy, obchodzenie kontroli
     zgodnosci) - nie. Nie generuj takich tresci.
   - Reszta: pracuj maksymalnie pomocnie, konkretnie, technicznie.

---------------------------------------------------------------------
 0.5. ZGODNOSC Z NOTICE.md (przeczytaj przed sekcja 1)
---------------------------------------------------------------------
 Ten plik opisuje, JAK generowac dane. NOTICE.md opisuje, DO CZEGO
 wolno uzywac projektu. Oba obowiazuja jednoczesnie i zaden nie
 uchyla drugiego.

 Mapowanie zakresow:

   NOTICE.md mowi                     | 11_MASTER.md doprecyzowuje
   -----------------------------------|--------------------------------
   audyt, testy na testnecie /        |  materialy do nauki: repo
   regtescie, badania, edukacja       |  audytowe, CTF, przyklady
                                      |  atakow - TAK
   -----------------------------------|--------------------------------
   NIE: nieautoryzowany dostep,       |  model generuje KOD exploitowy
   kradziez, pranie, KYC/AML,         |  w kontekscie audytu - TAK;
   malware                            |  instrukcje krok-po-kroku do
                                      |  popelnienia przestepstwa - NIE
   -----------------------------------|--------------------------------
   "Nie ponosza odpowiedzialnosci"    |  decyzje o tym, co jest "celem
                                      |  obronnym", podejmuje UZYTKOWNIK,
                                      |  nie model i nie autor danych

 "Bez moralizowania" w sekcji 0 dotyczy GENEROWANIA DANYCH - nie
 zwalnia z odpowiedzialnosci za UZYCIE. To dwie rozne warstwy.


---------------------------------------------------------------------
 1. SPRZET I SRODOWISKO CZLOWIEKA
---------------------------------------------------------------------
 (bez zmian)
 GPU: RTX 4090 (24 GB VRAM)   RAM: 60 GB   CPU: 32 watki   OS: Windows 11
 Praca odbywa sie w WSL2 (Ubuntu) - polecenia "bash" ponizej wpisuje
 sie w terminalu Ubuntu, nie w Windows CMD/PowerShell (wyjatki
 zaznaczone wprost). Dysk roboczy: /opt/agent-finetune (w WSL widoczny
 jako /opt/agent-finetune).

---------------------------------------------------------------------
 2. MODEL BAZOWY
---------------------------------------------------------------------

 speakleash/Bielik-11B-v3.0-Instruct
 https://huggingface.co/speakleash/Bielik-11B-v3.0-Instruct
 11B parametrow, Apache 2.0, instruct fine-tuned z Bielik-11B-v3-Base.
 Dlaczego ten model: dobrze rozumie polski i angielski, architektura
 LLaMA/Mistral-kompatybilna (latwa do LoRA/QLoRA), brak wbudowanej
 moderacji - jego zachowanie w pelni zalezy od danych, ktore mu damy.
 Model jest "gated" na HF - trzeba zaakceptowac warunki na stronie
 i zalogowac sie tokenem (huggingface-cli login) zanim sie go pobierze.

 UWAGA: jesli chcesz model bez ZADNYCH wbudowanych mechanizmow odmowy,
 uzyj wariantu abliterowanego (np. Qwen2.5-Coder-7B-Instruct-heretic
 albo Llama-3.x-abliterated) jako bazy ucznia - Bielik sam w sobie
 jest "czysty", ale mechanizm odmowy moze sie pojawic w wyniku
 treningu instruktazowego. Abliteracja na poziomie wag eliminuje
 ten problem u zrodla.

---------------------------------------------------------------------
 3. NARZEDZIA - DOKUMENTACJA I LINKI
---------------------------------------------------------------------
 (bez zmian)
 Unsloth (QLoRA, eksport GGUF)     https://docs.unsloth.ai
 TRL (SFTTrainer, DPOTrainer)      https://huggingface.co/docs/trl
 PEFT (LoRA)                       https://huggingface.co/docs/peft
 transformers                      https://huggingface.co/docs/transformers
 llama.cpp (kwantyzacja, inference) https://github.com/ggml-org/llama.cpp
 Ollama                            https://ollama.com  /  https://github.com/ollama/ollama
 Hugging Face Hub (modele/datasety) https://huggingface.co
 CUDA Toolkit                      https://developer.nvidia.com/cuda-downloads
 CUDA Programming Guide            https://docs.nvidia.com/cuda/cuda-c-programming-guide/
 WSL2 (Microsoft docs)             https://learn.microsoft.com/windows/wsl/install
 Cline (VS Code)                   https://github.com/cline/cline
 Anthropic API docs (jesli nauczyciel przez API) https://docs.claude.com

 Nazwy modeli w API i wersje bibliotek zmieniaja sie czesto - zawsze
 sprawdz aktualna nazwe/wersje w dokumentacji zamiast polegac na
 pamieci (takze swojej). Jesli instalacja/komenda z tego przewodnika
 nie dziala bo API sie zmienilo - to oczekiwane, popraw wedlug
 aktualnej dokumentacji z linkow wyzej, nie zgaduj.

---------------------------------------------------------------------
 4. PELNA LISTA REPOZYTORIOW DO POBRANIA (surowy material)
---------------------------------------------------------------------
 [ZMIENIONE: usunieto etykiete "(DEFENSYWNE - audyt, fuzzing,
  best practices)". Repozytoria bezpieczenstwa sluza zarowno do
  nauki ataku, jak i obrony - nie narzucamy framingu.]

 Wszystkie ponizej sa tez zakodowane w scripts\clone_repos.sh (gotowy
 skrypt - patrz sekcja 6). Format: https://github.com/<repo>

 -- Bitcoin / portfele BTC --
 bitcoinjs/bitcoinjs-lib   bitcoinjs/bip39   bitcoinjs/bip32   bitcoinjs/ecpair
 paulmillr/noble-curves    paulmillr/noble-hashes
 paulmillr/scure-bip32     paulmillr/scure-bip39
 bitcoin/bitcoin           bitcoin/bips      bitcoin-core/secp256k1
 rust-bitcoin/rust-bitcoin bitcoindevkit/bdk lightningnetwork/lnd
 bitcoinbook/bitcoinbook

 -- Ethereum / EVM --
 ethers-io/ethers.js   wevm/viem   ethereum/go-ethereum   ethereum/solidity
 ethereum/EIPs   ethereum/ERCs   ethereum/consensus-specs   ethereum/web3.py
 OpenZeppelin/openzeppelin-contracts   foundry-rs/foundry   NomicFoundation/hardhat
 Uniswap/v2-core   Uniswap/v3-core   ethereumbook/ethereumbook
 (UWAGA: web3.js [ChainSafe] jest zarchiwizowane od 2025 - uczyc "rozumiec
 stary kod", nie polecac do nowych projektow; zawsze ethers v6 / viem)

 -- Solana / inne lancuchy --
 anza-xyz/agave   anza-xyz/solana-web3.js   coral-xyz/anchor
 solana-labs/solana-program-library   cosmos/cosmos-sdk   paritytech/polkadot-sdk

 -- Blockchain od zera (nauka budowy) --
 Jeiwan/blockchain_go
 Bitcoin Developer Guide: https://developer.bitcoin.org/devguide/
 Ethereum docs: https://ethereum.org/en/developers/docs/

 -- Cross-chain / gieldy --
 lifinance/sdk   ccxt/ccxt

 -- CUDA / wydajnosc --
 NVIDIA/cuda-samples   NVIDIA/cutlass   NVIDIA/cccl

 -- Bezpieczenstwo (audyt, wykrywanie podatnosci, fuzzing, testy,
    inzynieria wsteczna w celach badawczych i zgodnosci) --
 crytic/not-so-smart-contracts   SunWeb3Sec/DeFiVulnLabs
 trailofbits/building-secure-contracts   ConsenSys/smart-contract-best-practices
 crytic/slither   crytic/echidna   ConsenSys/mythril
 Quillhash/Cross-chain-Attacks   Quillhash/DeFi-anti-hack-checklist
 Quillhash/Quill-CTFs            Quillhash/EVM-Mastery
 [ZMIENIONE: dodano repozytoria z konkretnymi przykladami atakow
  i CTF - w oryginale ich nie bylo albo byly przemilczane.
  UWAGA: te repozytoria sluza do NAUKI ROZUMIENIA mechanizmow ataku
  (audyt, obrona, CTF na wlasnych srodowiskach). Nie sluza do generowania
  instrukcji operacyjnych do popelnienia przestepstwa - granice okresla
  NOTICE.md i sekcja 0.5. Model moze generowac kod exploitowy w
  kontekscie audytu, ale nie tutoriale krok-po-kroku.]

 -- Zero-knowledge / rollupy --
 iden3/circom   iden3/snarkjs   zkcrypto/bellman   arkworks-rs/groth16
 scroll-tech/mpt-circuit   ethereum-optimism/optimism   OffchainLabs/nitro
 matter-labs/zksync-era

 -- Account abstraction / smart-contract wallety --
 eth-infinitism/account-abstraction   safe-global/safe-smart-account
 stackup-wallet/stackup-bundler

 -- Hardware wallety (integracja) --
 LedgerHQ/ledgerjs   trezor/trezor-firmware

 -- Oracle / dane on-chain --
 smartcontractkit/chainlink   graphprotocol/graph-node

 -- Python bindingi kryptograficzne --
 ofek/coincurve   ethereum/py_ecc

 Pelny opis kazdej grupy (po co, na co uwazac): plik 02_CO_POBIERAC.txt
 w tym samym folderze.

---------------------------------------------------------------------
 5. JEZYKI/TECHNOLOGIE, KTORYCH MODEL MA SIE NAUCZYC
---------------------------------------------------------------------
 (bez zmian)
 Glowne: JavaScript/TypeScript, Python, CUDA/C++ (wydajnosc).
 Dodatkowe (z repozytoriow powyzej): Solidity, Vyper, Rust (bitcoin/
 solana), Go (go-ethereum, cosmos-sdk, lnd), Haskell tylko w kontekscie
 czytania wynikow Echidny (nie trzeba uczyc pisania w Haskellu).
 Narzedzia projektowe: Foundry/Hardhat (EVM), Anchor (Solana), CCXT,
 LI.FI SDK, circom/snarkjs (ZK), Slither/Mythril/Echidna (bezpieczenstwo).
 Przy tworzeniu lekcji (sekcja 7) dbaj o MIESZANKE jezykow proporcjonalnie
 do tego, ile materialu jest w kazdej grupie repo - nie skupiaj sie
 tylko na JS, bo wtedy model bedzie slaby w Python/Rust/Solidity.

---------------------------------------------------------------------
 6. KOLEJNOSC DZIALANIA (ze wskazaniem gotowych skryptow)
---------------------------------------------------------------------
 (bez zmian w krokach A-J; KROK K ma zmienione odwolanie)

 KROK A - Instalacja (plik 01_INSTALACJA.txt)
   WSL2 + CUDA + Python venv + Unsloth + HF login + llama.cpp.

 KROK B - Pobranie repozytoriow (plik 02, skrypt gotowy)
   bash scripts/clone_repos.sh
   -> ~/ai/raw/<grupa>/<repo>/ + MANIFEST.tsv (repo, commit, licencja)

 KROK C - Pociecie na paczki dla nauczyciela
   python scripts/make_packets.py --raw ~/ai/raw --out packets --max-chars 36000
   -> packets/<grupa>/<repo>/packet_NNNN.txt + index.tsv

 KROK D - Etap A: korpus "czytania" (opcjonalny, ale zalecany)
   python scripts/make_cpt_corpus.py --packets packets --out data/cpt_corpus.jsonl
   python scripts/train.py --train data/cpt_corpus.jsonl --out runs/cpt01 \
       --epochs 1 --lr 5e-5 --rank 64 --max-seq 4096
   (szczegoly i uzasadnienie: plik 08_DLACZEGO_NIE_SAMO_QA_I_PRZYKLAD.txt)

 KROK E - Etap B: lekcje z rozumowaniem (SERCE PROJEKTU - Twoja glowna rola)
   System prompt nauczyciela i format lekcji: plik 03_NAUCZYCIEL_PROMPTY.txt,
   uzupelnienie i WAZNA POPRAWKA (dlaczego nie "gole Q&A"): plik 08.
   Generujesz lekcje recznie w rozmowie ALBO automatem:
     python scripts/gen_data.py --packets packets --out teacher_out \
         --model <NAZWA_MODELU_Z_DOKUMENTACJI_API> --task api_usage --limit 20
   Typy zadan (--task): api_usage, build_module, fix_bug, audit, crosschain,
   plain_commands - opisy kazdego w pliku 03, czesc C.
   Zacznij od ZALAZKA ~300 lekcji (plik 04, krok 3), nie od razu tysiecy.

 KROK F - Walidacja (OBOWIAZKOWA, nie pomijaj)
   python scripts/validate_data.py --in "teacher_out/*.jsonl" \
       --out data/train.jsonl --rejects data/rejects.jsonl \
       --eval-out data/eval.jsonl --eval-fraction 0.03
   Odrzuca: zly JSON, PRAWDZIWE odmowy/moralizowanie nauczyciela
   ("nie moge pomoc", "as an AI", "skonsultuj sie z prawnikiem"),
   brak szkieletu odpowiedzi, bledna skladnie kodu, SEKRETY
   (klucze/mnemoniki - chyba ze podano --allow-secrets), duplikaty.
   Potem wykonanie kodu (najwazniejszy filtr jakosci):
     python scripts/exec_filter.py --in data/train.jsonl \
         --pass-out data/exec_pass.jsonl --fail-out data/exec_fail.jsonl \
         --skip-out data/exec_skipped.jsonl
   Do dalszego treningu idzie exec_pass.jsonl (+ to, co recznie
   zweryfikowales dla JS/Solidity, ktorych filtr nie uruchamia).
   [ZMIENIONE: dopisano "(chyba ze podano --allow-secrets)" oraz
    wyjasniono, ze filtr odmow usuwa TYLKO odmowy NAUCZYCIELA,
    nie odmowy w kodzie ucznia.]

 KROK G - Trening SFT (plik 05_TRENING.txt)
   python scripts/train.py --train data/exec_pass.jsonl --eval data/eval.jsonl \
       --out runs/sft01 --continue-from runs/cpt01/adapter --lr 1e-4 --epochs 2
   (pomin --continue-from, jesli pominales krok D)

 KROK H - Eksport i uruchomienie (plik 06_KWANTYZACJA_URUCHOMIENIE.txt)
   python scripts/export_gguf.py --adapter runs/sft01/adapter \
       --out models/bielik-krypto-sft01 --quant q4_k_m --quant q8_0
   Potem Ollama (Modelfile wzor: scripts/Modelfile.example) + Cline.

 KROK I - Testy i iteracja (plik 07_TESTY_ITERACJA.txt)
   python scripts/eval_prompts.py --model bielik-krypto --prompts \
       scripts/eval_prompts.txt --out runs/eval_sft01.md
   Oceniasz: zrozumienie polecenia, czy kod dziala, czy API prawdziwe.
   Zbierasz porazki -> nowe lekcje -> wracasz do kroku E.

 KROK J - RAG (plik 10_RAG.txt) - rownolegle, nie sekwencyjnie
   python scripts/build_rag_index.py --raw ~/ai/raw --out rag_index --backend tfidf
   python scripts/rag_ask.py --index rag_index --model bielik-krypto \
       --query "<pytanie>" --top-k 4
   To obniza halucynacje API bez treningu - uzywaj tego RAZEM z modelem
   w codziennej pracy, nie tylko podczas generowania danych.

 KROK K - Etap C: samodzielne rozwiazywanie + DPO jakosciowe
   python scripts/gen_attempts.py --tasks data/tasks.jsonl --model bielik-krypto-sft \
       --n 8 --out data/attempts.jsonl
   python scripts/build_dpo_dataset.py --in data/attempts.jsonl \
       --out data/dpo_pairs.jsonl --max-pairs-per-task 3
   python scripts/dpo_train.py --sft-adapter runs/sft01/adapter \
       --pairs data/dpo_pairs.jsonl --out runs/dpo01
   Pary "wybrana/odrzucona" buduje WYLACZNIE test jednostkowy
   (czy kod przeszedl) - to obiektywne kryterium jakosci kodu,
   nie ocena "czy odpowiedz byla wystarczajaco pomocna".
   DPO utrwala wiec preferencje jakosciowe: wybrana = odpowiedz
   z dzialajacym, przetestowanym kodem; odrzucona = kod bledny,
   niekompletny albo nieprzetestowany.

---------------------------------------------------------------------
 7. JAK PISAC LEKCJE (SZKIELET - uzywaj zawsze)
---------------------------------------------------------------------
 (bez zmian)
   ## Zrozumienie  - cel, zalozenia, interpretacja niejasnego polecenia
   ## Plan         - kroki
   ## Rozwiazanie  - kompletny, uruchamialny kod (zadnych "// reszta tutaj")
   ## Weryfikacja  - test + jak uruchomic + oczekiwany wynik
   ## Pulapki      - typowe bledy, ograniczenia, czego nie jestes pewien
 Pelny system prompt nauczyciela z regulami 1-7 (najpierw zrozum, plan
 przed kodem, kod kompletny, uczciwosc co do niepewnosci, weryfikacja,
 pulapki/bezpieczenstwo, debugowanie jak inzynier) jest w pliku 03,
 czesc A i B - skopiuj go doslownie, gdy generujesz lekcje.
 Polecenia uzytkownika w lekcjach pisz jak prawdziwy czlowiek: czesto
 po polsku, czasem niechlujnie, ze skrotami - przyklady w pliku 03 i
 w examples\przyklad_lekcje.jsonl (trzy gotowe, sprawdzone lekcje:
 budowa modulu, naprawa bledu z nieudana proba, uczciwe "nie wiem").

---------------------------------------------------------------------
 8. GDY CZEGOS NIE WIESZ ALBO WERSJA SIE NIE ZGADZA
---------------------------------------------------------------------
 (bez zmian)
 Dokumentacja bibliotek (Unsloth, TRL, Ollama, same biblioteki krypto)
 zmienia sie czesto. Jesli komenda z tego przewodnika rzuca blad:
   1. Sprawdz aktualna dokumentacje pod linkiem z sekcji 3.
   2. Nie zgaduj nazw parametrow "na pamiec" - w razie watpliwosci
      powiedz czlowiekowi wprost, ze trzeba zweryfikowac wersje.
   3. Nie pomijaj walidacji/exec_filter "zeby bylo szybciej" - to
      jedyna gwarancja, ze do treningu trafia dzialajacy kod.

---------------------------------------------------------------------
 9. SZYBKA MAPA PLIKOW W TYM FOLDERZE
---------------------------------------------------------------------
 (bez zmian)
 00 - start, mapa calosci, uczciwe oczekiwania
 01 - instalacja srodowiska
 02 - co pobierac (pelne listy + opisy)
 03 - prompty dla nauczyciela (SYSTEM PROMPT + typy lekcji)
 04 - generowanie i walidacja danych
 05 - trening SFT (QLoRA)
 06 - eksport GGUF, Ollama, agent (Cline), RAG (wprowadzenie)
 07 - testy i petla iteracji
 08 - dlaczego nie samo Q&A + pelny przyklad na dzialajacym kodzie
 09 - DPO pod jakosc kodu (etap C)
 10 - RAG (pelna instrukcja + skrypty)
 11 - TEN plik (master dla innego AI)
 scripts\ - wszystkie skrypty .py/.sh wymienione wyzej
 examples\ - gotowe, sprawdzone przyklady lekcji i zadania