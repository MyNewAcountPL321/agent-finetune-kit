================================================================================
 19. TRENING QWEN3-CODER-30B NA ROZMOWACH Z CLINE + DANYCH BIELIKA
 Stan: 2026-11-28.  Czytaj razem z: 11_MASTER, 13.1_WIEDZA_AGENTA, 17_RUNDA2.
================================================================================

CEL
  Douczyc NOWY model bazowy (Qwen3-Coder-30B-A3B abliterated) na:
    (1) PRAWDZIWYCH rozmowach agenta z Cline  (archiwum sesji, ~930 rozmow),
    (2) TYCH SAMYCH danych, na ktorych uczylismy Bielika (dataset_wartosciowy).
  Efekt: model agentowy (tool-use) z wiedza krypto-kodu, BEZ wzorcow odmowy.

--------------------------------------------------------------------------------
 0. CO JUZ MAMY (stan zweryfikowany, nie zgadywany)
--------------------------------------------------------------------------------
 A) MODEL QWEN (KOMPLETNY, pobrany):
      /opt/agent-finetune/models/qwen3-coder-30b-ablit        (57 GB, 13 shardow)
      huihui-ai Qwen3-Coder-30B-A3B-Instruct (abliterated).
      Architektura: Qwen3MoeForCausalLM - MoE: 48 warstw, 128 ekspertow,
      8 ekspertow/token, hidden 2048, vocab 151936, kontekst 262144.
      30B parametrow RAZEM, ~3B AKTYWNYCH na token.
      Brak plikow .incomplete, 13/13 shardow czyta sie poprawnie -> pobrany.
      Model ma WLASNY szablon czatu (chat_template.jinja) z tool-callingiem
      w formacie <tool_call><function=...><parameter=...></parameter></function></tool_call>
      i parser qwen3coder_tool_parser.py (vLLM).

 B) ARCHIWUM ROZMOW CLINE (zrodlo danych agentowych):
      ORYGINAL:  ~/.cline/data/sessions/<id>/<id>.messages.json   (930 plikow, 811 MB)
      KOPIA:     /opt/agent-finetune/dataset_cline/sessions_raw/ (901 folderow, 806 MB)
      >>> PRACUJEMY NA KOPII. Oryginalow w ~/.cline NIE dotykamy.
      Format jednej sesji:
        { system_prompt, model, cwd, origin, messages: [ {role, content: [bloki]} ] }
        bloki: text | thinking | tool_use | tool_result
        role: user/assistant;  wyniki narzedzi przychodza jako role=user
        z blokami tool_result (tool_use_id, name, content).
      Narzedzia uzywane w archiwum (zliczone):
        run_commands 2128 | read_files 1455 | editor 802 | search_codebase 219
        fetch_web_content 20 | ask_question 16 | bash 2

 C) DANE BIELIKA (te same, na ktorych uczylismy Bielika):
      dataset_wartosciowy/train.jsonl        10 922 lekcji (bez narzedzi)
      dataset_wartosciowy/train_split.jsonl  10 722 (train) + eval.jsonl 200
      dataset_wartosciowy/round2_train.jsonl    871 (lekcje agentowe + probka starych)
      Sklad (plik 15): 82% Solidity, 9% audyty, 4% polski, 4% paczki, ~0,2% Opus.
      Uwaga: te dane sa JUZ oczyszczone z odmow (plik 15, etap 8) - ale builder
      i tak przepuszcza je przez filtr drugi raz (kontrola).

 D) NARZEDZIA PROJEKTU, KTORE WYKORZYSTUJEMY:
      lekcje_claudeopus/narzedzia/cline_tools.json       schematy 6 narzedzi Cline 1:1
      lekcje_claudeopus/narzedzia/cline_system_prompt.tpl prawdziwy system prompt Cline
      lekcje_claudeopus/narzedzia/agentfmt2.py           (wzorzec konwersji canonical->native)

--------------------------------------------------------------------------------
 0b. FORMAT NARZEDZI - JAK TO JEST ROZWIAZANE (najwazniejszy detal)
--------------------------------------------------------------------------------
 Sesje Cline maja wlasny format wywolan narzedzi. Qwen3-Coder ma WLASNY, natywny
 (XML <tool_call><function=...><parameter=...>). Gdybysmy uczyli na formacie Cline
 bez konwersji, model walczylby z wlasnym chat template przy inferencji.

 JAK TO ROBIMY (i dlaczego to jest poprawne):
   * konwerter zapisuje lekcje w formacie OpenAI (role system/user/assistant/tool,
     tool_calls[].function.arguments jako DICT) - to format wymiany, nie format
     docelowy,
   * scripts/train.py renderuje lekcje PRAWDZIWYM szablonem czatu Qwen
     (apply_chat_template) -> Cline'owe tool_calls zamieniaja sie w natywny XML
     Qwen: <tool_call>\n<function=read_files>\n<parameter=files>\n[...]\n</parameter>
     \n</function>\n</tool_call>, a wyniki w <|im_start|>user\n<tool_response>...
   * na inferencji uzywamy TEGO SAMEGO szablonu (llama.cpp --chat-template-file),
     wiec trening i serwer sa zgodne 1:1.

 Czyli: NIE trenujemy na formacie Cline - trenujemy na natywnym formacie Qwen.
 Potwierdzone w karcie modelu Qwen3-Coder-30B-A3B-Instruct: "Agentic Coding
 supporting for most platform such as Qwen Code, CLINE, featuring a specially
 designed function call format", a przyklad w karcie podaje arguments jako dict.

--------------------------------------------------------------------------------
 0c. ROZMOWANIE: "thinking" -> "Plan:" (Qwen3-Coder NIE jest modelem myslacym)
--------------------------------------------------------------------------------
 Karta modelu: "This model supports only non-thinking mode and does not generate
  thinking</think> blocks in its output."

 Dlatego bloki "thinking" z sesji Cline NIE ida do pola reasoning_content
 (szablon Qwen i tak by je zrenderowal jako  thinking, czego model nie zna),
 tylko sa doklejane do tresci asystenta jako jawny prefiks "Plan: ...".
 To ta sama konwencja, ktora user zastosowal w lekcje_claudeopus/plan/
 (scripts/thinking_to_plan.py, MARK = "Plan: ").

 Przelacznik: --thinking-as text (domyslne) | think | drop
--------------------------------------------------------------------------------
 0d. FILTR MODELI - UCZYMY TYLKO NA NAJLEPSZYCH ROZMOWACH (decyzja usera)
--------------------------------------------------------------------------------
 W archiwum jest ~30 roznych modeli. User zdecydowal: zostawiamy TYLKO
 Claude (Opus/Sonnet) + DeepSeek. Reszta wypada (Nemotron, StepFun, Qwen-Coder,
 GLM, diffusiongemma, llama-3.1-8b - dawaly slabszy kod).

 Lista: scripts/cline_sessions_to_lessons.py -> stala KEEP_MODELS.

 WAZNE: sesja NIE ma jednego modelu - model jest zapisany PER TURA
 (message.modelInfo). Struktura: {"id": "deepseek/deepseek-v4-flash",
 "provider": "cline"} - nazwa jest w polu "id", NIE "model"!
 (Na tym sie juz raz wywrocilismy - filtr lapal "?" i wywalal wszystko.)

 Polityka (--model-policy):
   pure (DOMYSLNA) - zostaw sesje tylko, gdy WSZYSTKIE tury asystenta sa z listy
                     (zero tresci ze slabych modeli). Mieszane sesje wypadaja.
   dominant        - wystarczy, ze model dominujacy jest na liscie.
   off             - bez filtra.

 PRZEGLAD (skad wiemy, ktore modele sa dobre):
   python scripts/review_cline_models.py --min-turns 50 --csv /tmp/modele.csv
   Liczy per model: tury, sesje (dominujace), % odmow, % odpowiedzi z kodem,
   srednia dlugosc. Ograniczenia metryk - patrz sekcja 9a.

--------------------------------------------------------------------------------
 1. NOWE SKRYPTY (co robi kazdy)
--------------------------------------------------------------------------------

 scripts/refusal_filter.py            WSPOLNY filtr odmow/moralizowania. Zbiera wzorce
                                      z validate_data.REFUSAL_PATTERNS + gen_lessons_
                                      from_packets.BAD_PATTERNS + dodatki pod dane
                                      agentowe. Autotest: python scripts/refusal_filter.py

 scripts/cline_sessions_to_lessons.py KONWERTER archiwum Cline -> lekcje JSONL.
                                      Z sesji buduje {"messages":[...],"tools":[...]}.
                                      WYCINA ODMOWY (domyslnie: ucina sesje przed
                                      pierwsza tura asystenta z odmowa; kazde trafienie
                                      do pliku audytu). Patrz sekcja 3.

 scripts/build_qwen_dataset.py        BUILDER datasetu: Cline + Bielik -> jeden zbior.
                                      Jednolici system prompt, zestaw narzedzi i format
                                      arguments; dedup; podzial train/eval; drugi przebieg
                                      filtra odmow. Patrz sekcja 4.

 scripts/qwen_chat_template.jinja     Szablon czatu Qwen z {% generation %} (dla
                                      --assistant-only-loss) i obsluga reasoning_content.
                                      Dla zwyklych tur renderuje 1:1 jak oryginal. Sekcja 5.

 scripts/train_qwen.sh                Uruchomienie treningu (domyslne parametry dla
                                      Qwen3-Coder-30B-A3B). Sekcja 6.

 scripts/train.py                     (ZMIENIONY) dodana flaga --chat-template.

--------------------------------------------------------------------------------
 2. PRZEBIEG (3 komendy)
--------------------------------------------------------------------------------
   cd /opt/agent-finetune

   # 1) kopia archiwum (raz; oryginaly w ~/.cline zostaja nietkniete)
   mkdir -p dataset_cline/sessions_raw
   cp -r ~/.cline/data/sessions/. dataset_cline/sessions_raw/

   # 2) rozmowy Cline -> lekcje  (domyslnie czyta z KOPII)
   /home/user/ai/venv/bin/python scripts/cline_sessions_to_lessons.py \
       --out dataset_cline/cline_lessons.jsonl \
       --refusals-out dataset_cline/refusals.jsonl --stats

   # 3) Cline + Bielik -> dataset Qwen
   /home/user/ai/venv/bin/python scripts/build_qwen_dataset.py \
       --bielik-round2 dataset_wartosciowy/round2_train.jsonl --stats

   # 4) trening
   ./scripts/train_qwen.sh --smoke      # najpierw smoke (sprawdz VRAM/format)
   ./scripts/train_qwen.sh              # pelny trening

--------------------------------------------------------------------------------
 3. CZYSZCZENIE ODMOW Z ROZMOW CLINE (najwazniejsze - zyczenie usera)
--------------------------------------------------------------------------------
 Dlaczego: wzorzec "Jako AI nie moge..." w danych to najgorszy mozliwy sygnal -
 uczy model odmawiac. W projekcie juz raz wycieto 271 takich lekcji (plik 15, etap 8).
 Rozmowy Cline sa od roznych modeli (DeepSeek/Opus/...), wiec odmowy tam sa.

 GDZIE SZUKAMY (domyslnie): tresc ORAZ blok "thinking" kazdej tury asystenta.
   Wyniki narzedzi NIE sa skanowane domyslnie (to prawdziwe outputy komend, nie
   odmowy modelu) - wlacz przez --scan-tools, jesli chcesz i tam.

 TRYBY (--refusal-mode):
   truncate (DOMYSLNY) - ucina sesje PRZED pierwsza tura asystenta z odmowa.
                         Zachowuje wartosciowy poczatek, ucina moment odmowy.
                         Jesli po obcieciu zostaje za malo tur -> sesja wypada.
   drop                - odrzuca CALA sesje przy pierwszym trafieniu (ostrzej).
   off                 - nie wycina, tylko raportuje (do audytu).

 AUDYT: kazde trafienie trafia do --refusals-out (domyslnie
   dataset_cline/refusals.jsonl): {session_id, model, pattern, snippet}.
   ZAWSZE sprawdz ten plik - jesli jakis wzorzec lapie za duzo (falszywy alarm),
   dopisz wyjatek w scripts/refusal_filter.py i uruchom ponownie.

 UWAGA o falszywych alarmach: wzorzec "jako model ..." zostal CELOWO zawezony do
 "jako model jezykowy / jako AI", zeby nie wycinac prawdziwej tresci o ML
 ("policzmy to jako model regresji"). Autotest: python scripts/refusal_filter.py
 (6/6 przypadkow zgodnych).

 Dodatkowo builder (sekcja 4) przepuszcza CALY zbior (takze dane Bielika) przez
 ten sam filtr - zeby zadna odmowa nie przejsc z zadnego zrodla.

--------------------------------------------------------------------------------
 4. BUILDER - CO DOKLADNIE ROBI (scripts/build_qwen_dataset.py)
--------------------------------------------------------------------------------
 Wejscie: dataset_cline/cline_lessons.jsonl + dataset_wartosciowy/train.jsonl
          (+ opcjonalnie round2_train.jsonl przez --bielik-round2)
 Wyjscie: dataset_qwen/qwen_train.jsonl, dataset_qwen/qwen_eval.jsonl

 Robi 4 rzeczy, bez ktorych trening sie wywali albo nauczy zlego:
  a) JEDNOLITY SYSTEM PROMPT Cline na poczatku KAZDEGO wiersza (lekcje Bielika
     nie mialy systemu). Model uczy sie dokladnie tego kontekstu, ktory dostanie
     w Cline.
  b) JEDNOLITY ZESTAW NARZEDZI w kazdym wierszu (5 narzedzi Cline Act).
     train.py uzywa Dataset.from_list -> pyarrow wymaga jednolitego schematu
     ("cannot mix struct and non-struct" - patrz komentarz w build_round2.py).
  c) arguments tool_calls ZAWSZE dict o wartosciach-stringach. Szablon Qwen
     robi arguments|items, a parser dla parametrow array/object robi json.loads
     -> listy/slowniki musza byc JSON-em ("[\"ls -la\"]"), nie Python repr ("['ls -la']").
     round2_train.jsonl ma arguments jako STRING -> builder je rozwija.
  d) FILTR ODMOW + dedup (po znormalizowanym pierwszym pytaniu usera).

  user w kazdym wierszu jest opakowany w <user_input mode="act">...</user_input>
  (tak jak robi to Cline). Wylaczenie: --no-wrap-user.

--------------------------------------------------------------------------------
 5. SZABLON CZATU QWEN (scripts/qwen_chat_template.jinja) - PO CO
--------------------------------------------------------------------------------
 Oryginalny szablon Qwen3-Coder ma DWA braki dla naszego treningu:
  (1) BRAK {% generation %} -> TRL (assistant_only_loss=True) NIE MOZE zamaskowac
      strat do tur asystenta. Bez tego model uczylby sie PRZEWIDYWAC wyniki
      narzedzi, czyli je zmyslac (dokladnie odwrotnosc celu).
  (2) BRAK obslugi reasoning_content -> bloki "thinking" z Cline przepadlyby.

 Nasz szablon naprawia oba:
  * {% generation %} obejmuje:  thinking...</think> + tresc + <tool_call> + <|im_end|>
    (EOS w masce jest KONIECZNY, inaczej model nie uczy sie konczyc odpowiedzi),
  * reasoning_content renderuje sie jako  thinking...</think>.

 GWARANCJA ZGODNOSCI: dla wiadomosci BEZ reasoning_content i BEZ tool_calls nasz
 szablon renderuje DOKLADNIE to samo, co oryginal (test porownawczy: True).
 Czyli na inferencji mozna uzyc tego samego szablonu bez rozjazdu z treningiem.

 KONTROLA MASKI (sprawdzone):
   tokenow asystenta: ~38 z 325 -> strata tylko na tym, co model ma generowac.
   Trenowany span: ' thinking\nPlan...\n\n\nOK.\n<tool_call>...<|im_end|>Gotowe.<|im_end|>'

--------------------------------------------------------------------------------
 6. TRENING - PARAMETRY I VRAM (RTX 4090 24 GB)
--------------------------------------------------------------------------------
 Model MoE: 4-bit wazy ~16-17 GB. Na 24 GB zostaje ~7 GB na aktywacje + KV.
   --max-seq 8192   BEZPIECZNY start (domyslny w train_qwen.sh)
   --max-seq 16384  na 24 GB zwykle OOM dla 30B MoE - uzywaj tylko gdy wiesz po co
   --max-seq 4096   gdy zabraknie VRAM:  MAXSEQ=4096 ./scripts/train_qwen.sh

 Pelna komenda (to samo, co robi train_qwen.sh):
   /home/user/ai/venv/bin/python scripts/train.py \
       --train dataset_qwen/qwen_train.jsonl \
       --eval  dataset_qwen/qwen_eval.jsonl \
       --base  models/qwen3-coder-30b-ablit \
       --chat-template scripts/qwen_chat_template.jinja \
       --out runs/qwen_sft01 \
       --max-seq 8192 --assistant-only-loss --no-packing \
       --epochs 2 --lr 2e-4 --rank 32 --batch 1 --grad-accum 16

 DLACZEGO TAKIE FLAGI (nie usuwaj):
   --assistant-only-loss  strata TYLKO na turach asystenta. Bez tego model uczy
                          sie przewidywac wyniki narzedzi = je zmyslac.
                          Wymaga {% generation %} w szablonie (sekcja 5).
   --no-packing           assistant_only_loss + packing to konflikt w czesci wersji
                          TRL (train.py i tak wylaczy packing, ale lepiej explicit).
   --chat-template        nasz szablon Qwen ({% generation %} + reasoning_content).
   --max-seq 8192         MoE + 4-bit: 16K na 24 GB zwykle OOM.

 OBSERWUJ: loss powinien spadac z ~1,2-1,8 do ~0,5-0,9. Jesli eval_loss rosnie
 gdy train loss spada -> przeuczenie (mniej epok / wiecej roznorodnych danych).
 Jesli model "gada glupoty"/powtarza -> lr za wysoki (zejdz do 1e-4).

--------------------------------------------------------------------------------
 7. WERYFIKACJA PO TRENINGU
--------------------------------------------------------------------------------
  # a) adapter istnieje?
  ls -la runs/qwen_sft01/adapter/

  # b) czy model emituje <tool_call>? (szybki test bez Cline)
  curl -s http://127.0.0.1:8080/v1/chat/completions -H 'Content-Type: application/json' -d '{
    "model":"qwen-coder","messages":[{"role":"user","content":"ile plikow w katalogu?"}],
    "tools":[{"type":"function","function":{"name":"run_commands",
      "description":"Runs shell commands","parameters":{"type":"object",
      "properties":{"commands":{"type":"array","items":{"type":"string"}}},
      "required":["commands"]}}}]}' | head -c 800

  # c) eksport GGUF i serwer - z NASZYM szablonem (llama.cpp):
  /home/user/ai/venv/bin/python scripts/merge_lora.py \
      --adapter runs/qwen_sft01/adapter --out models/qwen-coder-merged16
  /home/user/ai/venv/bin/python /home/user/ai/llama.cpp/convert_hf_to_gguf.py \
      models/qwen-coder-merged16 --outfile models/gguf/qwen-coder-bf16.gguf --outtype bf16
  /home/user/ai/llama.cpp/build/bin/llama-quantize \
      models/gguf/qwen-coder-bf16.gguf models/gguf/qwen-coder-q4_k_m.gguf q4_k_m
  # serwer MUSI uzywac tego samego szablonu:
  /home/user/ai/llama.cpp/build/bin/llama-server -m models/gguf/qwen-coder-q4_k_m.gguf \
      --alias qwen-coder --jinja \
      --chat-template-file scripts/qwen_chat_template.jinja \
      -ngl 99 -c 32768 --cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on --port 8080

  # d) podlaczenie Cline:
  cline auth -p openai-compatible -k local -m qwen-coder -b http://127.0.0.1:8080/v1

--------------------------------------------------------------------------------
 8. PULAPKI (kosztowaly juz czas w tym projekcie - nie powtarzaj)
--------------------------------------------------------------------------------
 1. --assistant-only-loss BEZ {% generation %} w szablonie = blad/cicha degradacja.
    Dlatego jest scripts/qwen_chat_template.jinja i flaga --chat-template.
 2. arguments tool_calls jako STRING dla szablonu Qwen = blad (arguments|items).
    Musi byc dict; wartosci listowe/slownikowe jako JSON-string. Builder to pilnuje.
 3. Mieszanie wierszy "z tools" i "bez tools" = pyarrow "cannot mix struct and
    non-struct". Builder daje KAZDEMU wierszowi ten sam zestaw narzedzi.
 4. `{% generation %}` bez "-" NIE ucina bialych znakow -> w renderze pojawiaja sie
    dodatkowe \n. W naszym szablonie jest `{%- generation %}` / `{%- endgeneration %}`.
 5. <|im_end|> MUSI byc w masce asystenta, inaczej model nie uczy sie konczyc.
 6. Nie kopiuj oryginalow ~/.cline - pracuj na dataset_cline/sessions_raw.
 7. Trening i scalanie LoRA naraz = OOM (merge 16-bit zjada ~22 GB RAM).
 8. pkill -f '<wzorzec>' zabija wlasna powloke, gdy wzorzec jest w komendzie.
    Uzyj: for p in $(ps -eo pid,args|grep '[c]line_sessions'|awk '{print $1}'); do kill $p; done

--------------------------------------------------------------------------------
 9. CO DALEJ (wg wartosci)
--------------------------------------------------------------------------------
 1. Wieksza pula lekcji agentowych: obniz --min-tool-calls/--min-assistant-turns
    w konwerterze (domyslnie 2/2) - wiecej krotszych sesji wejdzie.
 2. Jesli chcesz wiecej danych: --drop-tools-policy keep (zostawia sesje uzywajace
    search_codebase; sprzeczne z regula z 17_RUNDA2 pkt 9 - swiadoma decyzja).
 3. DPO/self-play (plik 09) na parach z testow - etap 2 po SFT.
 4. RAG po ~/ai/raw (plik 10) - dokladnosc API bez treningu.
 5. Porownanie Qwen vs Bielik na tych samych promptach (scripts/eval_prompts.txt).

================================================================================
 10. DECYZJE I USTALENIA Z SESJI 2026-11-28 (czytaj PRZED uruchomieniem)
================================================================================

 10.1 SKLAD DATASETU = DOKLADNIE to, czym trenowano Bielika + sesje Cline + polski
   Bielik runda 1:  dataset_wartosciowy/train_split.jsonl   (10 722)
   Bielik runda 2:  dataset_wartosciowy/round2_train.jsonl    (871)
   (eval.jsonl 200 bylo trzymane osobno - dlatego train_split, nie train)
   + sesje Cline (dataset_cline/cline_lessons.jsonl)  -> tysiace lekcji agentowych
   + polski (20%): 04_polski.jsonl, extra/general_pl.jsonl, pl_glossary.jsonl,
     pl_dict.jsonl (Tatoeba/kaikki/pl-ds-dict)
   Builder domyslnie bierze DOKLADNIE te pliki - nie trzeba nic podawac.

 10.2 DZIELENIE DLUGICH SESJI (nie obcinanie!)
   Sesja agentowa ma czesto 100-800 wiadomosci. Wczesniej 1 sesja = 1 lekcja
   obcieta do ~24k znakow -> z 520 sesji wychodzilo 520 krotkich lekcji i 90%
   tresci przepadalo. TERAZ: kazda dluga sesja jest CIETA NA OKNA, kazde <= --max-seq.
   Efekt: 520 sesji -> 4180 lekcji (8x wiecej danych), bez gubienia tresci.
   Okno zaczyna sie na prawdziwej turze usera (<user_input ...>) i jest przycinane
   tak, by po RENDERZE zmiescic sie w limicie (liczy PRAWDZIWY tokenizer, nie szacunek
   "znaki/3" - ten zawodzil: 471/520 lekcji bylo za dlugich).

 10.3 FILTR MODELI (decyzja usera)
   Zostawiamy TYLKO Claude (Opus/Sonnet) + DeepSeek. Reszta wypada.
   Model jest PER TURA w message.modelInfo - UWAGA: nazwa jest w polu "id",
   NIE "model"! Polityka "pure": zostaje sesja, gdy WSZYSTKIE tury sa z listy.

 10.4 ROZUMOWANIE: po angielsku mysli, po polsku odpowiada
   Zmierzone na 88 951 turach: rozumowanie jest w 95,4% ANGIELSKIE (PL 3,5%).
   To normalne - modele mysla po angielsku. Decyzja usera: NIE tlumaczymy
   rozumowania, wystarczy ze model ODPOWIADA po polsku. Dlatego:
     * thinking -> "Plan: ..." w tresci asystenta (Qwen3-Coder nie jest modelem
       myslacym, nie ma kanalu  thinking),
     * dodane lekcje jezykowe PL<->EN (patrz 10.5), zeby wymusic polska odpowiedz.
   Rozklad dlugosci rozumowania (dla ciekawosci): brak 19,6% | <200 zn. 18,4% |
   200-800 21,8% | 800-2000 16,8% | >2000 23,4%. Srednia 1571 znakow (~524 tok).
   Czyli 40% tur ma >=800 znakow planu - model ma z czego uczyc sie planowania.

 10.5 LEKCJE JEZYKOWE PL<->EN (skad)
   * OPUS-Tatoeba en-pl (55 930 par zdan) - pobrane, uzyte 8000 par -> 16 000 lekcji
       https://object.pouta.csc.fi/OPUS-Tatoeba/v2023-04-12/moses/en-pl.txt.zip
   * kaikki.org (Wiktionary PL, 897 MB) - WYCINEK 125 MB, hasla z angielskimi odpowiednikami
       https://kaikki.org/dictionary/Polish/kaikki.org-dictionary-Polish.jsonl
   * pl-ds-dict (slownik Data Science EN->PL, 11 hasel) - git clone -b source
       https://github.com/pl-ds-dict/pl-ds-dict.github.com
   * scripts/gen_pl_glossary.py - wlasny glosariusz domenowy (246 terminow, 792 lekcje)
   Wszystko sklada scripts/dict_to_lessons.py -> dataset_cline/pl_dict.jsonl

 10.6 WALIDACJA (kwalifikacja lekcji agentowych)
   scripts/validate_cline_lessons.py - osobny walidator, bo validate_data.py wymaga
   szkieletu "## Zrozumienie" i rol user/assistant (odrzucilby kazda lekcje z narzedziami).
   Sprawdza: strukture, SPOJNOSC petli narzedzi (kazde wywolanie ma wynik, nazwa w
   schemacie, wymagane parametry), brak odmow, render w limicie tokenow.
   Wynik po naprawach: 4180 lekcji -> 3883 (92,9%) kwalifikuje sie.

 10.7 PUŁAPKI ZLAPANE W TEJ SESJI (nie powtarzaj)
   * message.modelInfo trzyma model w polu "id", nie "model".
   * Szacunek tokenow po znakach ZAWIODL - liczyc prawdziwym tokenizerem.
   * `{% generation %}` bez "-" nie ucina bialych znakow (dodatkowe \n w renderze).
   * <|im_end|> MUSI byc w masce asystenta (inaczej model nie uczy sie konczyc).
   * Cline ma narzedzia spoza cline_tools.json (bash, team_task, team_spawn_teammate)
     - wywolania do nich trzeba wyciac, bo nie przejda kwalifikacji.
   * Sesje Cline czesto koncza sie wynikiem narzedzia (role=tool), nie odpowiedzia
     asystenta - to POPRAWNE przy --assistant-only-loss (zero straty), ale walidator
     nie moze wymagac "ostatnia = assistant".
   * kill/pkill z wzorcem obecnym we wlasnej komendzie zabija wlasna powloke.
   * 1 sesja = 1 lekcja to strata danych - dlugie sesje trzeba CIAC na okna.
   * ARROW DOPELNIA BRAKUJACE KLUCZE JAKO None! Gdy `messages`/`tools` sa kolumnami
     Arrow, pyarrow scala struktury i wstawia None w miejsca brakujacych pol:
       - w schemacie narzedzia: properties.<inna_nazwa> = None -> szablon robil
         `param_fields.keys()` i padal: "'None' has no attribute 'keys'",
       - w argumentach wywolania: <parameter=files> = None -> model zobaczylby
         "<parameter=files>\nNone\n</parameter>".
     ROZWIAZANIE (jest w scripts/qwen_chat_template.jinja): pomijac pary, gdzie
     wartosc jest None/pusta, i pomijac properties, ktore nie sa mapping.
     To byl powod bledu smoke-testu - sprawdzaj po kazdej zmianie szablonu.
   * FA2 = False nie jest problemem: xformers.ops.memory_efficient_attention
     dziala (mslk 1.4.0+cu130), a flash-attn 2.8.x nie ma wheeli na PyPI
     (tylko zrodla) - NIE instalowac go na sile.
   * JAK POZNAC, ZE TRENING SIE DUSI NA VRAM (a nie kompiluje kerneli):
       nvidia-smi pokazuje 100% util, ale MOC ~87 W (4090 powinien 250-400 W),
       a w dmesg leci:
           misc dxg: dxgk: dxgkio_make_resident: Ioctl failed: -12
       (-12 = ENOMEM) -> sterownik WSL nie ma gdzie zaalokowac pamieci i mieli
       danymi przez PCIe. Krok NIGDY sie nie skonczy.
     Wniosek: max-seq 8192 + rank 32 dla 30B MoE NIE MIESCI SIE na 24 GB
     (24 057 / 24 564 MiB = 98%). Zmniejsz RANK (16 lub 8) i/lub MAXSEQ.
     Sprawdzaj dmesg po starcie: dmesg | tail -5

================================================================================
 11. HIPOTEZA DO PRZETESTOWANIA: ranga LoRA dla MoE (NIE pewnik!)
================================================================================
 Status: HIPOTEZA. Zapisz, przetestuj po treningu, dopiero potem wyciagnij wnioski.
 Nie traktuj tego jako "wiemy, ze ranga 8 to za malo".

 11.1 STAN FAKTYCZNY (zmierzony, nie zgadywany)
 ------------------------------------------------------------------------------
 Architektura (models/qwen3-coder-30b-ablit/config.json):
   num_experts           128
   num_experts_per_tok   8          (8 z 128 aktywnych na token)
   num_hidden_layers     48
   hidden_size           2048       (maly! dlatego LoRA jest tania)
   moe_intermediate_size 768
   decoder_sparse_step   1          (KAZDA warstwa ma ekspertow)
   model_type            qwen3_moe

 Co realnie trenujemy (adapter_config.json + klucze w adapter_model.safetensors):
   r = 8, lora_alpha = 8, dropout = 0.0, bez DoRA/rsLoRA
   576 tensorow = 288 modulow x (lora_A + lora_B):
     384  self_attn.{q,k,v,o}_proj          <- attention
     192  mlp.experts + mlp.experts.base_layer  <- EKSPERCI
   Trainable = 321 257 472 (1.04% z 30.85 B)
   => EKSPERCI to ~98% budzetu trenowalnych parametrow.

 UWAGA na pulapke odczytu: adapter_config.json ma pole `target_modules`,
 ktore wypisuje TYLKO attention:
     (?:model\.layers\.\d+\.self_attn\.(k_proj|o_proj|q_proj|v_proj))
 To NIE znaczy, ze eksperci sa pomijane! Unsloth scala ekspertow w modul
 `mlp.experts` i zapisuje go osobno - widac go w kluczach safetensors,
 ale nie w tym regexie. Zeby sprawdzic, patrz na KLUCZE adaptera, nie na
 target_modules:
     python -c "from safetensors import safe_open; \
       f=safe_open('.../adapter_model.safetensors',framework='pt'); \
       print([k for k in f.keys() if 'experts' in k][:3])"

 11.2 HIPOTEZA (do sprawdzenia, nie do wiary)
 ------------------------------------------------------------------------------
 MoE + LoRA przy niskiej randze moze uczyc slabiej niz dense przy tym samym
 procencie parametrow, bo:
   - kazdy token aktywuje tylko 8 z 128 ekspertow, wiec gradient per krok
     trafia do waskiej czesci sieci (reszta uczy sie wolniej),
   - adaptujemy jednoczesnie routing i podzbior ekspertow, a nie jedna
     spojna reprezentacje.

 PRZEWIDYWANY OBJAW, jesli hipoteza jest prawdziwa:
   po treningu model jest "prawie jak base, tylko troche inny" - odpowiada
   w stylu danych, ale nie wchlonal wiedzy domenowej.

 WAZNE: ten sam objaw moze miec INNE przyczyny (za malo danych, zly LR,
 za krotko, zbyt agresywny filtr lekcji). Dlatego to hipoteza, a nie diagnoza.

 11.3 JAK PRZETESTOWAC (po zakonczeniu tego treningu)
 ------------------------------------------------------------------------------
 Krok 1: zmierz PUNKT ODNIESIENIA - nie oceniaj "na oko".
     python scripts/run_benchmark.py --base models/qwen3-coder-30b-ablit \
         --out runs/bench_base.md
     python scripts/run_benchmark.py --adapter runs/qwen_sft01/adapter \
         --out runs/bench_sft01.md
     python scripts/compare_benchmarks.py runs/bench_base.json runs/bench_sft01.json
   Patrz szczegolnie na kategorie: `ogolne` (regresja), `honesty`, `web`.

 Krok 2: jesli wynik jest slaby - podnies RANGE, nie zmieniaj wszystkiego naraz.
   Ranga 8 -> 64 to 8x wiecej parametrow LoRA. Sprawdz VRAM PRZED startem:
     RANK=64 lora_alpha=128 MAXSEQ=4096 ./scripts/train_qwen.sh --smoke
   W train.py lora_alpha = args.rank, wiec dla alpha=128 potrzeba osobnego
   parametru - albo zostaw alpha=rank (prostsze, tez dziala).
   Na 24 GB: r=64 prawdopodobnie wymaga MAXSEQ=4096 (nie 8192).

 Krok 3: rozwaz zamrozenie ekspertow (odwrotna hipoteza).
   Czasem lepszy efekt daje trenowanie TYLKO attention (routing zostaje
   zamrozony) - zwlaszcza gdy zadanie dotyczy stylu, a nie nowej wiedzy.
   To test kontrolny: jesli attention-only wypada podobnie jak z ekspertami,
   to eksperci nie wnosza nic i mozna trenowac taniej.

 Krok 4: zapisz wynik w tym pliku (sekcja 12) zanim zmienisz cokolwiek innego.
   Jedna zmienna naraz - inaczej nie bedziesz wiedzial, co zadzialalo.

 11.4 CHECKPOINTY I DYSK - sprawdzone, NIE jest zagrozeniem
 ------------------------------------------------------------------------------
 Czesty blad w rozumowaniu: "save_steps=25 przy 2206 krokach = ~88 checkpointow,
 a model 30B to kilka-kilkanascie GB na checkpoint -> 167+ GB".

 BLAD W TYM ROZUMOWANIU: to NIE sa checkpointy pelnego modelu. To adaptery
 LoRA (321M parametrow), a nie 30B wag. Zmierzone:

   1 checkpoint = 1.9 GB
     adapter_model.safetensors   1.285 GB  (321M x 4 B, fp32)
     optimizer.pt                0.653 GB  (stan optymalizatora)
   save_total_limit = 3   (train.py:289)  -> trzymane sa tylko 3 NAJNOWSZE
   zmierzone na dysku:   3 checkpointy = 5.5 GB, STABILNE (nie rosnie)
   wolne miejsce:        388 GB

 => Sufit to ~5.7 GB, nie 167 GB. Bezpieczne dla calego treningu.

 GDYBY zabraklo miejsca (objawy):
   - trening pada na zapisie checkpointu, nie na kroku treningowym,
   - w logu "OSError: [Errno 28] No space left on device".
   Ratunek bez restartu: zwieksz SAVE_STEPS (rzadsze checkpointy) albo
   zmniejsz save_total_limit w train.py. RESUME=1 wznawia od ostatniego.

 UWAGA na przyszlosc: jesli kiedys przejdziesz na pelny fine-tuning (nie LoRA),
 checkpoint bedzie mial 60+ GB (wagi + optimizer) i limit 3 da 180+ GB.
 Wtedy save_total_limit=1 albo zapis tylko adaptera.

================================================================================

================================================================================
 KONIEC. Jesli cos jest nieaktualne - zaktualizuj ten plik.
================================================================================

================================================================================
