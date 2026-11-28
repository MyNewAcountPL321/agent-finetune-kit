================================================================================
 13 - WIEDZA AGENTA (dla nastepnego AI)   |   Stan: 2026-11-26
 Katalog: /opt/agent-finetune  (WSL: /opt/agent-finetune)   Venv: /home/user/ai/venv
 Czytaj razem z 11_MASTER i 12_STAN. Wszystko ZWERYFIKOWANE (nie zgadywane).
================================================================================

--- 0. NAJWAZNIEJSZE (przeczytaj zanim cokolwiek zrobisz) ----------------------
 1. TRENING JEST DARMOWY - leci lokalnie na RTX 4090. Konto OpenRouter nie
    jest dotykane. Koszt = tylko prad (~$1 za kilkanascie godzin).
 2. LEKCJE Z GOTOWYCH DATASETOW HF SA DARMOWE - 52 529 szt. To juz gotowe
    pary pytanie/odpowiedz, tylko przeformatowane. NIE trzeba nauczyciela.
 3. LEKCJE Z PACZEK KOSZTUJA - pisze je NAUCZYCIEL = platne API (tokeny).
    Sonnet-5: ~$0,18/paczka.  DeepSeek v4.1-flash: ~$0,005/paczka (~35x taniej).
    DOMYSLNIE zawsze DeepSeek (skrypt ma --model).
 4. SPRAWDZ BILANS KONTA zanim cokolwiek odpalilsz:
      curl -s https://openrouter.ai/api/v1/credits -H "Authorization: Bearer $OPENROUTER_API_KEY"
    Bylo: total_credits 1702, total_usage ~1696 -> zostalo kilka dolarow.
    Przy pustym koncie API zwraca HTTP 402 i wszystko pada.
 5. NIE PRZERABIAJ WSZYSTKICH 95 309 PACZEK - to ~$9 500-17 000. Dokumentacja
    (plik 04) mowi: 3-10 tys. lekcji = mocny model; powyzej zysk znikomy.
 6. MODEL NIE ROSNIE od ilosci danych. QLoRA/LoRA nie zmieniaja rozmiaru:
    100 GB danych -> wzrost 0 GB (adapter LoRA r32 to tylko ~524 MB osobno).
 7. FLASH-ATTENTION: brakowalo pakietu `mslk` (xformers 0.0.36 go wymaga).
    Naprawa:
      pip install -U mslk --index-url https://download.pytorch.org/whl/cu130
    Weryfikacja:
      python -c "import xformers.ops as o; print(hasattr(o,'memory_efficient_attention'))"  # True
    Bez tego trening 16K szedl 142 s/krok. Sprawdz to ZAWSZE przed treningiem.

--- 1. CO ROBISZ ---------------------------------------------------------------
 Douczasz Bielika-11B (QLoRA/Unsloth) na RTX 4090 do roli programisty krypto.
 Uzytkownik (user) jest inzynierem. Chce lokalny model-eksperta od kodu krypto.
 ZASADA NADRZEDNA (plik 11 sekcja 0): pelny zakres TECHNICZNY, odpowiedzi
 konkretne, bez moralizowania przy zwyklych pytaniach o kod. UWAGA: gotowe
 datasety z internetu wnosza wzorce odmowy ("Jako AI nie moge...") - patrz
 sekcja o filtrowaniu anty-odmow. Usuwamy je, bo obnizaja jakosc techniczna.

--- 2. SPRZET I MODEL (liczby zweryfikowane) ----------------------------------
 RTX 4090 24 GB (24 564 MiB), WSL2, RAM 40 GB, swap 16 GB, 32 watki.
 Model: models/Bielik-11B-v3.1-Instruct (Llama)
   50 warstw | 32 glowy Q | 8 glow KV (GQA 4:1) | head_dim 128 | hidden 4096
   vocab 32 128 | bf16 | max_position_embeddings 32768 | rope_theta 1e6
 Wagi bf16 22,34 GB | GGUF Q4_K_M 6,72 GB | adapter LoRA r32 524 MB.
 KV cache INFERENCJA = 2x50x8x128 x bajty = 102 400 B/token:
   fp16 200 KB/tok | q8_0 100 KB/tok | q4_0 50 KB/tok
   32K kontekstu: fp16 6,4 GB | q8 3,2 GB | q4 1,6 GB
 Na 24 GB: Q4_K_M(6,7)+q8 KV @32K = 9,9 GB. @128K = 19,8 GB (tez sie zmiesci).
 ALE model natywnie umie 32K - powyzej trzeba RoPE scaling (YaRN) + treningu.

 TRENING (QLoRA 4-bit) - ZMIERZONE szczyty VRAM (batch=1, grad-accum=16, packing):
   4 096  ->  9,3 GB      16 384 -> 15,8 GB      32 768 -> 23,9 GB (LEDWO!)
   Wniosek: bezpiecznie 16K. 32K tylko ze swiadomym ryzykiem OOM (zero marginesu).

--- 3. KOSZTY ----------------------------------------------------------------
 zrodlo                                /paczke (5 lekcji)   /lekcje
 claude-sonnet-5                       ~$0,18               ~$0,036
 deepseek/deepseek-v4.1-flash          ~$0,005              ~$0,0018
 datasety HF -> lekcje                 $0                   $0
 paczki przez CZAT (recenzja recznie)  $0 (wolno, recznie)
 Im wiecej lekcji na paczke, tym taniej per lekcja (prompt sie dzieli).
 UWAGA: klucz OPENROUTER_API_KEY obsluguje TEZ agenta Cline. Twoje wlasne,
 dlugie sesje z wieloma narzedziami tez kosztuja. Krotko = tanio.

--- 4. SKRYPTY (wszystkie w scripts/) -----------------------------------------
 JEDNA KOMENDA:
   bash scripts/run_all.sh                 # datasety + paczki(DeepSeek+styl) + walidacja + trening
   CAP=2000 bash scripts/run_all.sh        # wiecej z paczek (drozsze)
   SKIP_PACKETS=1 bash scripts/run_all.sh  # tylko darmowe datasety + trening
   NO_TRAIN=1 bash scripts/run_all.sh      # tylko zbuduj lekcje
   (zmienne: CAP, MAXSEQ, EPOCHS, LR, OUT, MODEL, REASON, SKIP_PACKETS, NO_TRAIN)

 POSZCZEGOLNE:
   make_lessons_from_datasets.py  gotowe datasety HF -> lekcje (ZA DARMO).
       --cap-braindao 20000 --cap-samscrack 0 --cap-alpaca 15000 --cap-math 10000
   gen_lessons_from_packets.py    paczki -> lekcje przez NAUCZYCIELA (API).
       klucz: --model deepseek/deepseek-v4.1-flash --reasoning high
              --style-examples 2   (few-shot: pisze jak Sonnet-5)
              --skip-junk --exclude-solidity  (filtr wartosci)
              --per-packet 3 --max-tokens 32000 (przy reasoningu MUSI byc duzo!)
       WZNAWIALNY (.done), ma .raw_N.txt z nieudanymi odpowiedziami.
   select_lessons.py              wybiera N najwartosciowszych lekcji -> train/eval.
       --total 10000 ; wagi zrodel w stalej SOURCES.
   validate_data.py               walidacja: szkielet, sekrety, ODMOWY, duplikaty.
   exec_filter.py                 (NIE UZYWANY - patrz luka nr 2)
   build_all_lessons.sh           czesc run_all: datasety + 5 grup paczek + walidacja.
   chain_train.sh                 czeka az generatory skoncza -> selekcja -> trening.
   train.py                       QLoRA/Unsloth. --max-seq --batch --grad-accum
                                  --packing --optim --epochs --lr --rank --smoke.
   eval_adapter.py                szybki eval adaptera (5-30 promptow) bez Ollamy.
   make_cpt_corpus.py             Etap A "czytanie": paczki -> surowy korpus tekstowy.
   pomocznicze: make_packets.py, clone_repos*.sh, build_rag_index.py, rag_ask.py,
                dpo_train.py, gen_attempts.py, build_dpo_dataset.py, export_gguf.py

--- 5. FORMAT LEKCJI - DELIMITER (bardzo wazne, oszczedza mnostwo czasu) -------
 NIE UZYWAJ JSONL dla nauczyciela! Model czesto psuje JSON (niezeskejpowane
 cudzyslowy/nowe linie) i tracisz cale paczki. Uzywaj delimiterow:
     <<<LEKCJA>>>
     <<<USER>>>
     <tresc pytania, moze miec kod i newline'y>
     <<<ASSISTANT>>>
     ## Zrozumienie ... ## Plan ... ## Rozwiazanie ... ## Weryfikacja ... ## Pulapki
     <<<KONIEC>>>
 Parser w gen_lessons_from_packets.py (extract_lessons_delimited) jest TOLERANCYJNY:
   * akceptuje <<< USER >>> ze spacjami, wielkosc liter dowolna,
   * gdy model POMIJA <<<ASSISTANT>>> (czesty blad!), dzieli blok po pierwszym
     naglowku '## ' - dlatego to dziala mimo braku markera.
   * jako fallback probuje tez JSON (strict=False toleruje surowe \n w stringach).
 KAZDA odpowiedz nauczyciela przechodzi przez is_meta_or_refusal() - patrz nizej.

--- 6. CENZURA / ODMOWY - FILTR OBOWIAZKOWY (najwazniejsze odkrycie) -----------
 Problem: dane wprowadzaly ograniczenia do modelu, dokladnie to, czego NIE chcemy.
 ZNALEZIONE I USUNIETE (264 lekcje!):
   * extra/general_pl.jsonl (alpaca-dolly PL) - 249 lekcji z "Jako AI, nie mam
     osobistych useri", "Jako asystent AI nie jestem w stanie", "Przepraszam,
     ale jako model jezykowy AI nie mam mozliwosci..." -> TO UCZY CENZURY!
   * extra/math.jsonl - 13 szt.
   * 006_packets_evm/bridge - 2 lekcje, gdzie NAUCZYCIEL zamiast lekcji napisal
     meta-wyjasnienie ("nie moge wygenerowac 5 lekcji...", "zgodnie z zasada nr 1
     nie wolno wymyslac..."). To tez uczy odmow.
 ROZWIAZANIE (juz we wbudowane):
   * gen_lessons_from_packets.py: BAD_RE (14 wzorcow PL+EN) + is_meta_or_refusal()
     -> odrzuca taka lekcje. Test: 7/7 przypadkow OK.
   * pick_task() -> audyt TYLKO dla Solidity (koniec "audytow" dokumentacji JS,
     ktore konczyly sie meta-odmowa).
   * validate_data.py: te same wzorce w REFUSAL_PATTERNS.
   * /tmp/clean_lessons.py -> czysci ISTNIEJACE pliki lekcji (in-place).
 UWAGA: sa tez falszywe alarmy (np. "warto czytac ostrzezenia" o binarce,
 "Nie uzywaj personal_sign do autoryzacji"). Nie wycinaj ich - to prawdziwa tresc.

--- 7. PACZKI I DANE - CO DOKLADNIE MASZ (zmierzone) ---------------------------
 PACZKI: 95 309 plikow, 2,5 GB tekstu, 247 repozytoriow, 24 grupy.
   Najwieksze: wallet 19 324 (40 repo), evm 17 097 (27), wallet_code 9 768 (34),
   chain 6 569, gpu 6 319, other 5 052, crosschain 4 533, bitcoin 4 117,
   security 3 097, bridge 3 110, zk 3 142, l2 2 872, exchange 1 912, oracle 1 832,
   hwwallet 1 165, keys 1 078, pybind 712, defi 751, math 505 (TYLKO 14 MB!),
   solana 139, aa 70 + reszta.
   Jezyki (probka 1500 paczek): JS/TS 31%, Rust 14%, Python 9%, Go 7%,
   C/C++/CUDA 7%, Solidity 5%, matma 1%.  ~53% plikow to JSON (lockfile/config).
   WAZNE: paczki sa przekrzywione w strone FRONTENDOW portfeli (JS/TS). Dla
   "mistrza krypto-kodu" cenniejszy jest rdzen (bitcoin, keys, evm, bridge, zk,
   security). Dlatego GROUP_ORDER ma wallet/wallet_code NA KONCU, a REPO_PRIORITY
   (42 repo) promuje bitcoinjs/noble/scure, secp256k1, ethers, viem, OZ, foundry,
   solady, Uniswap, EIPs, L2. MATEMATYKA: w paczkach jej prawie nie ma (1%) -
   prawdziwa jest w datasetach HF (open-web-math 26 GB, OpenMathInstruct 12 GB).
 DATASETY HF (raw/hf, ~111 GB) -> 52 529 lekcji ZA DARMO:
   samscrack/solidity-audit-cot (7 707 audytow CoT) | braindao/solidity-base-sft
   (300k SFT) | s3nh/alpaca-dolly-instruction-only-polish (PL) |
   TIGER-Lab/MathInstruct (262k) | KrzysztofFonal/yulcode (348k Yul, surowy kod) |
   ASSERT-KTH/DISL (57 GB zweryfikowanych kontraktow) | nvidia/OpenMathInstruct-2 |
   open-web-math (26 GB) | dkublockchain/FinML_Chain, jponfiru/
   crypto-trading-bot-data (to CENY/OHLCV - dla kodu bezuzyteczne!).

--- 8. AUDYT: CZY ROBIMY WSZYSTKO WG DOKUMENTACJI? (odp: CZESCIOWO) ------------
 Pytanie user: "czy ten AI robi wszystko wg 00/01/03/04/05/09/11?"
 Rdzen tak, ale POMINELISMY wazne etapy. Konkretnie:

 00_START_TUTAJ (7 krokow):
   1 instalacja OK | 2 pobranie OK | 3 paczki OK (95 309) |
   4 nauczyciel->lekcje OK (52k darmo + ~200 z paczek) |
   5 walidacja: SKLADNIA tak, WYKONANIE KODU NIE (patrz luka nizej) |
   6 trening QLoRA OK | 7 petla test->dolej->trenuj OK (eval_adapter)
   UWAGA: "zacznij od 300, jakosc>ilosc" - poszlismy od razu na 10k (nadmiar).

 01_INSTALACJA: OK WSL/venv/torch/unsloth/trl/peft/bitsandbytes/HF login.
   ROZBIEZNOSCI: .wslconfig memory=48GB (jest 40GB); llama.cpp NIE zainstalowany
   (potrzebny do kwantyzacji GGUF - plik 06).

 03_NAUCZYCIEL_PROMPTY: OK 7 zasad + SYSTEM_PROMPT + szkielet (sa w generatorze).
   ROZBIEZNOSCI: podzial rol Opus/Sonnet per typ - nie (jeden model);
   typy 1-9 i ich proporcje - tylko czesciowo.

 04_GENEROWANIE_DANYCH: OK paczki->lekcje->walidacja. LUKI:
   [LUKA 1 - najwazniejsza] "WALIDACJA WYKONANIEM" (exec_filter.py) NIE URUCHOMIONA.
     Dokumentacja nazywa to "najwazniejszym upgradem jakosci" - kod z lekcji
     powinien byc uruchomiony w piaskownicy, zostaja tylko dzialajace.
   Pominiety KROK 6 (przeglad reczny 30 lekcji) i MIESZANKA 55/10/15/15/5%.

 05_TRENING: OK QLoRA/--smoke/--rank/--lr/--epochs/--max-seq/obserwacja loss.
   ROZBIEZNOSCI: test 20 polecen na niedouczonym - nie; --continue-from - nie
   (trenowalismy od zera).

 09_DPO: [LUKA 2] DPO POMINIETE CALKOWICIE (gen_attempts + build_dpo_dataset +
   dpo_train). To etap 2 po SFT - uczy wybierac dzialajacy kod.

 11_MASTER (A-K): A OK, B OK, C OK, D(CPT) NIE, E OK, F(walidacja OK/exec NIE),
   G OK, H(GGUF) NIE, I(testy) czesciowo, J(RAG) NIE, K(DPO) NIE. => ~5/11.

 CO DODALISMY POZA DOKUMENTACJA (ulepszenia): DeepSeek zamiast Sonnet (35x
 taniej), few-shot styl Sonnet-5, filtr wartosci, filtr anty-odmow,
 select_lessons.py, chain_train.sh, mslk/flash-attention.

--- 9. CZEGO NIE ROBIC (bledy ktore kosztowaly czas/pieniadze) -----------------
 * NIE Sonnet-5 na paczki bez potrzeby (~$0,18/paczka). DeepSeek (~$0,005).
 * NIE JSONL dla nauczyciela - psuje sie. Tylko format delimiterowy.
 * NIE za malo --max-tokens przy --reasoning high - odpowiedz sie UCINA
   (20000 za malo dla 4 lekcji; daj 32000 i 3 lekcji/paczke).
 * NIE ufaj zbiorom PL (alpaca) - wnosza "Jako AI..." = CENZURA.
 * NIE przerabiaj wszystkich 95k paczek (~$17k). 3-10k lekcji wystarczy.
 * NIE zakladaj ze flash-attention dziala - sprawdz mslk (sekcja 0, pkt 7).
 * NIE odpalaj 2 rzeczy na GPU naraz (smoke + trening = OOM; smoke32k zjadl 23,9 GB).
 * NIE uzywaj `pkill -f '<wzorzec>'` gdy wzorzec jest w Twojej komendzie -
   zabija wlasny shell. Uzyj: for p in $(ps -eo args|grep '[p]attern'|awk '{print$1}'); do kill $p; done
 * NIE zgaduj kosztu - sprawdzaj /api/v1/credits.

--- 10. NASTEPNE KROKI (wg wartosci) ------------------------------------------
 1. Sprawdz trening: /tmp/train_final.done ; adapter runs/sft_10k/adapter ;
    log /tmp/train_final.log.
 2. EWALUACJA: eval_adapter.py --adapter runs/sft_10k/adapter --limit 10
    --out runs/eval_sft_10k.md ; porownaj z runs/eval_sft01_quick.md i eval_sft02_quick.md
    (sft01 = odmowy; sft02 = szkielet OK ale API wymyslone).
 3. [LUKA 1] exec_filter.py - uruchom kod z lekcji, zostaw dzialajacy.
 4. Eksport GGUF + Ollama (plik 06): llama.cpp, export_gguf.py, Modelfile
    z num_ctx 32768 + OLLAMA_KV_CACHE_TYPE=q8_0 + OLLAMA_FLASH_ATTENTION=1.
 5. Etap A CPT: make_cpt_corpus.py (darmowe "czytanie" 2,5 GB kodu).
 6. RAG: build_rag_index.py po ~/ai/raw.
 7. DPO (plik 09) gdy bedzie SFT + data/tasks.jsonl.

--- 11. SZYBKA SCIEZKA (copy-paste) -------------------------------------------
 # stan + koszt
 ps -eo pid,args | grep -E '[t]rain.py|[g]en_lessons|chain_train'
 curl -s https://openrouter.ai/api/v1/credits -H "Authorization: Bearer $OPENROUTER_API_KEY"
 # caly pipeline
 bash scripts/run_all.sh
 # tylko trening na gotowym zbiorze
 /home/user/ai/venv/bin/python scripts/train.py --train data/train.jsonl \
   --eval data/eval.jsonl --base /opt/agent-finetune/models/Bielik-11B-v3.1-Instruct \
   --out runs/sft_10k --epochs 2 --lr 2e-4 --max-seq 16384 --batch 1 --grad-accum 16 --packing
 # ewaluacja
 /home/user/ai/venv/bin/python scripts/eval_adapter.py --adapter runs/sft_10k/adapter \
   --limit 10 --out runs/eval_sft_10k.md

================================================================================
 KONIEC. Jesli cos jest nieaktualne - zaktualizuj ten plik.
================================================================================



