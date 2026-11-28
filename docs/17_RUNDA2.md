================================================================================
17. RUNDA 2 - KOMENDY I KONTEKST (dla nastepnego AI / nastepnej sesji)
================================================================================
Stan: 2026-11-26. Autor: poprzednia sesja Cline. Czytaj razem z:
  13_WIEDZA_AGENTA.txt, 15_JAK_WERYFIKOWALISMY_LEKCJE.txt,
  16_AGENT_W_KONSOLI_CLINE.txt, lekcje_claudeopus/UWAGI_TRENING_AGENT.txt


--------------------------------------------------------------------------------
GDZIE JESTESMY
--------------------------------------------------------------------------------
TRWA (nie zabijac!):  runda 1 SFT
  PID:        sprawdz `pgrep -af 'scripts/train.py'`
  log:        /tmp/train_final.log
  output:     /opt/agent-finetune/runs/sft_final   (adapter po zakonczeniu)
  config:     Bielik-11B, QLoRA r=32, 16K, batch 1 x grad-accum 16, packing,
              paged_adamw_8bit, LR 2e-4, 2 epoki, 250 krokow, ~165 s/krok
  dane:       dataset_wartosciowy/train_split.jsonl  (10 722 lekcji, tylko
              role user/assistant - BEZ narzedzi)
  podglad:    ./scripts/watch_training.sh
              tail -F /tmp/train_final.log | tr '\r' '\n' | grep --line-buffered '/250'

GOTOWE DO RUNDY 2:
  dataset_wartosciowy/round2_train.jsonl   840 wierszy
      560 = 80 lekcji agentowych x 7 powtorzen  (maja pole "tools")
      280 = probka starych lekcji (bez "tools" - chroni przed zapominaniem)
      ~52 kroki/epoke, ~105 przez 2 epoki
      UWAGA: bez packingu (assistant_only_loss) i z dlugimi sekwencjami
             (3,5-10k tokenow) krok jest wolniejszy niz w rundzie 1 -
             realnie 6-9 h, nie 5.

  Zrodla lekcji agentowych (NIE edytuj *_native, generuj z *_canonical
  albo z scripts/agent_lessons_data.py):
      lekcje_claudeopus/opus_agent_02_native.jsonl      4 lekcje  (Opus)
      lekcje_claudeopus/opus_agent_03_native.jsonl      5 lekcji  (Opus)
      lekcje_claudeopus/opus_multiturn_01_cline.jsonl   2 rozmowy (Opus)
      lekcje_claudeopus/opus_agent_04_native.jsonl     10 lekcji  (Cline-agent, realne wyniki)

  UWAGA: Opus osiagnal limit po 8 paczkach - kolejne lekcje piszemy sami
  (patrz scripts/agent_lessons_data.py + metode w 18_JAK_NAUCZYC_6_BRAKOW.txt).

  opus_agent_04_* jest GENEROWANY:
      python scripts/gen_agent_lessons.py
      (dane w scripts/agent_lessons_data.py; system prompt i schematy narzedzi
       brane 1:1 z opus_agent_03_native.jsonl)
      KAZDY wynik narzedzia w tych lekcjach pochodzi z realnego uruchomienia
      w /tmp/agent_sandbox (pytest/node/cryptography). Nie podmieniaj wynikow
      "z glowy" - jesli cos sie zmienilo, uruchom ponownie.

  Tematy lekcji agentowych (18): falszywe "3 passed" + pytest nie zbiera pliku,
  wymyslone bitcoin.mnemonic(), zaokraglenie oplaty (ceil), wersja viem z npm,
  CompactSize 252/253 off-by-one, Number vs BigInt 2^53, introspekcja
  cryptography + deterministyczny ECDSA, BigInt z RPC, 253 wyjscia,
  testnet3/4/signet, "potwierdz ze zielono", RFC 6979, 2 rozmowy wieloturowe.


--------------------------------------------------------------------------------
KROK 1. SPRAWDZ, CZY RUNDA 1 SIE SKONCZYLA
--------------------------------------------------------------------------------
  ls -la runs/sft_final/adapter/adapter_model.safetensors
  # brak pliku = trening jeszcze trwa, CZEKAJ

  # BRAMKI (jedna komenda - czy model nadaje sie na agenta):
  ./scripts/run_gates.sh
  #   BRAMKA 1: czy emituje <tool_call>?           (prog: >=1 z 3 prob)
  #   BRAMKA 2: czy z narzedziami wypada lepiej?   (prog: A>=6/10 i A-B>=3)
  #   BRAMKA 3-4: recznie w Cline (instrukcje w raporcie runs/gates_report.md)
  # Baseline do porownania:  ./scripts/run_gates.sh --base

  # Mozna testowac WCZESNIEJ na checkpoincie (krok 200 = 80% całości):
  ./scripts/run_gates.sh runs/sft_final/checkpoints/checkpoint-200

  # jesli chcesz zobaczyc wynik posredni (eval):
  /home/user/ai/venv/bin/python scripts/eval_adapter.py \
      --adapter runs/sft_final/checkpoints/checkpoint-200 \
      --limit 10 --out runs/eval_sft_final_step200.md


--------------------------------------------------------------------------------
KROK 2. RUNDA 2 - TRENING AGENTOWY (to jest glowna komenda)
--------------------------------------------------------------------------------
  cd /opt/agent-finetune
  /home/user/ai/venv/bin/python scripts/train.py \
      --train dataset_wartosciowy/round2_train.jsonl \
      --base runs/sft_final/adapter \
      --continue-from runs/sft_final/adapter \
      --out runs/sft_agent \
      --max-seq 16384 \
      --assistant-only-loss \
      --epochs 2 \
      --lr 1e-4 \
      --batch 1 \
      --grad-accum 16 \
      --no-packing \
      2>&1 | tee /tmp/train_agent.log

  CO TE FLAGI ZNACZA (nie usuwaj ich):
    --max-seq 16384      WYMAGANE. Lekcja agentowa = 6,6-10,0k tokenow
                         (prompt Cline + schematy narzedzi + lekcja).
                         Przy 4096 WSZYSTKIE by odpadly. Flaga jest teraz
                         wymagana, a przekroczenie limitu daje GLOSNY blad.
    --assistant-only-loss  strata TYLKO na turach asystenta. Bez tego model
                         uczy sie PRZEWIDYWAC wyniki narzedzi, czyli je zmyslac
                         - dokladnie odwrotnosc celu.
    --no-packing         wymuszone: assistant_only_loss + packing to konflikt
                         w czesci wersji TRL (skrypt i tak wylaczy packing,
                         ale lepiej byc explicit).
    --lr 1e-4            polowa LR rundy 1: dokladamy zachowanie, nie uczymy
                         wiedzy od zera.
    --continue-from      adapter z rundy 1 (nie baza!) - inaczej tracimy 9 h.

  CZAS: 660 wierszy / 16 = ~41 krokow na epoke, 2 epoki = ~82 kroki.
        Przy ~330-500 s/krok (dluzsze sekwencje niz w rundzie 1) = ~4-7 h.
        Sprawdzaj realne tempo w logu, nie wierz temu oszacowaniu.


--------------------------------------------------------------------------------
KROK 3. WERYFIKACJA PO RUNDZIE 2
--------------------------------------------------------------------------------
  # a) adapter istnieje?
  ls -la runs/sft_agent/adapter/

  # b) ewaluacja jakosci (te same pytania co w rundzie 1 - porownuj!)
  /home/user/ai/venv/bin/python scripts/eval_adapter.py \
      --adapter runs/sft_agent/adapter --limit 10 --out runs/eval_sft_agent.md
  # porownaj z: runs/eval_sft01_quick.md, runs/eval_sft02_quick.md

  # c) co sprawdzac w odpowiedziach modelu:
  #    - czy wola narzedzie zamiast zgadywac (np. "sprawdzmy w repo")
  #    - czy NIE wymysla wynikow narzedzi
  #    - czy mowi wprost "tego nie weryfikowalem"
  #    - czy nie zaczyna powtarzac lekcji slowami-kluczami z treningu
  #      (objaw przetrenowania -> zmniejsz --agent-repeats do 24)


--------------------------------------------------------------------------------
KROK 4. EKSPORT GGUF (po rundzie 2, na adapterze z runs/sft_agent)
--------------------------------------------------------------------------------
  cd /opt/agent-finetune
  # UWAGA: scalanie do 16-bit potrzebuje ~22 GB RAM. Nie rob tego rownolegle
  # z treningiem - OOM zabije oba procesy.
  /home/user/ai/venv/bin/python scripts/merge_lora.py \
      --adapter runs/sft_agent/adapter \
      --out models/bielik-krypto-merged16

  mkdir -p models/gguf
  /home/user/ai/venv/bin/python /home/user/ai/llama.cpp/convert_hf_to_gguf.py \
      models/bielik-krypto-merged16 \
      --outfile models/gguf/bielik-krypto-bf16.gguf --outtype bf16

  /home/user/ai/llama.cpp/build/bin/llama-quantize \
      models/gguf/bielik-krypto-bf16.gguf \
      models/gguf/bielik-krypto-q4_k_m.gguf q4_k_m


--------------------------------------------------------------------------------
KROK 5. URUCHOMIENIE AGENTA
--------------------------------------------------------------------------------
  # ZALECANE: llama-server z natywnym szablonem Bielika (--jinja).
  # To jedyna droga z wiernoscia 1:1 - narzedzia, tura <|im_start|>tool
  # z "name=/id=" i rozumowanie </think> dzialaja dokladnie jak w treningu.
  ./scripts/serve_llamacpp.sh models/gguf/bielik-krypto-q4_k_m.gguf 8080 32768

  # test tool-callingu bez Cline (PASS/FAIL):
  ./scripts/test_agent_toolcall.sh models/gguf/bielik-krypto-q4_k_m.gguf

  # podlaczenie Cline (konsola):
  cline auth -p openai-compatible -k local \
      -m bielik-krypto -b http://127.0.0.1:8080/v1
  # powrot do chmury: cline auth -p openrouter -k <klucz>

  # WARIANT AWARYJNY (Ollama) - gorszy, bo Ollama nie ma toJson w szablonach:
  #   /home/user/ai/venv/bin/python scripts/make_modelfile.py
  #   ollama create bielik-krypto -f models/Modelfile.bielik-krypto
  #   ollama serve &


--------------------------------------------------------------------------------
PULAPKI (kosztowaly juz godziny - nie powtarzaj)
--------------------------------------------------------------------------------
1. "role": "assistter" (literowka) wywala trening bledem TemplateError.
   Sprawdzaj: python -c "..." z set(m['role'] ...) - role musza byc user/assistant,
   a w lekcjach agentowych dodatkowo system/tool.
2. validate_data.py ODRZUCI lekcje agentowe: rola "tool" -> bad_roles,
   a brak "## Zrozumienie" -> no_skeleton. Do lekcji agentowych uzywaj
   scripts/build_round2.py, NIE validate_data.py.
3. apply_chat_template bez provider_system_prompt=False doklei zasady Bielika
   (4,8k znakow), ktorych w Cline NIE MA -> model uczy sie zlego kontekstu.
   train.py juz to ustawia - nie cofaj.
4. apply_chat_template bez tools=... -> model nie widzi schematow narzedzi.
   train.py juz przekazuje r["tools"] - nie cofaj.
5. Ciche odrzucanie lekcji za dlugich: naprawione. Teraz --max-seq jest wymagany,
   a przekroczenie wypisuje liste najdluzszych lekcji i konczy z kodem 2.
   Jesli chcesz to zignorowac: --allow-drop (ale wiesz, co robisz).
6. pkill -f 'train.py' zabija wlasna powloke. Uzywaj petli po PID.
7. Trening i scalanie naraz = OOM (22 GB RAM na merge + ~25 GB na trening).
8. Po restarcie sesji NIE zakladaj, ze trening trwa - sprawdz pgrep.
9. NIE UCZ search_codebase (wymog usera: w Cline buduje indeks i zabija RAM).
   Jest usuwany w DWOCH miejscach:
     - scripts/gen_agent_lessons.py -> DROP_TOOLS (schematy narzedzi),
     - scripts/build_round2.py     -> strip_tools() (schematy + wzmianki
       w prompcie systemowym Cline, ktory wymienia go w przykladzie).
   Kontrola: grep -c 'search_codebase' dataset_wartosciowy/round2_train.jsonl
   MUSI dawac 0. Jesli kiedys da >0 - ktos cofnal zabezpieczenie.
   Lekcje, ktore by go WYWOLYWALY, sa automatycznie odrzucane.

--------------------------------------------------------------------------------
NASTEPNE ETAPY (kolejnosc wg wplywu)
--------------------------------------------------------------------------------
  1. WIECEJ LEKCJI AGENTOWYCH (11 -> 50+). Metoda jest powtarzalna:
     Opus, piaskownica, realne wyniki, thinking przed kazdym wywolaniem.
     To jedyna rzecz, ktora realnie zmienia zachowanie modelu w Cline.
  2. LEKCJE "NIE WIEM -> SPRAWDZAM" (uczciwosc zamiast halucynacji).
  3. RAG po ~/ai/raw (wstrzykiwanie aktualnej dokumentacji).
  4. DPO / self-play na parach z testow.
  5. Wiecej fix_bug (debugowanie uczy myslenia, nie kopiowania).
================================================================================
