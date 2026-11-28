================================================================================
16. JAK URUCHOMIC AGENTA (BIELIK) W KONSOLI CLINE
================================================================================

CEL: Bielik ma dzialac jako agent w Cline - sam wolac narzedzia
(run_commands, editor, read_files, search_codebase, fetch_web_content,
ask_question), czytac wyniki i konczyc zadanie.

KOLEJNOSC: najpierw trening (runs/sft_final), potem scalanie + serwer.


--------------------------------------------------------------------------------
KROK 1. TRENING (trwa) -> adapter
--------------------------------------------------------------------------------
  runs/sft_final/adapter         (po ~9 h od startu)


--------------------------------------------------------------------------------
KROK 2. SCALENIE + KWANTYZACJA
--------------------------------------------------------------------------------
  python scripts/merge_lora.py \
      --adapter runs/sft_final/adapter \
      --out models/bielik-krypto-merged16

  /home/user/ai/venv/bin/python /home/user/ai/llama.cpp/convert_hf_to_gguf.py \
      models/bielik-krypto-merged16 \
      --outfile models/gguf/bielik-krypto-bf16.gguf --outtype bf16

  /home/user/ai/llama.cpp/build/bin/llama-quantize \
      models/gguf/bielik-krypto-bf16.gguf \
      models/gguf/bielik-krypto-q4_k_m.gguf q4_k_m

UWAGA (RAM): scalanie do 16-bit potrzebuje ~22 GB. Rob to PO treningu.


--------------------------------------------------------------------------------
KROK 3. SERWER - DWIE DROGI
--------------------------------------------------------------------------------

>>> A) ZALECANA: llama-server --jinja  (wiernosc 1:1 z treningiem)
--------------------------------------------------------------------------------
  ./scripts/serve_llamacpp.sh models/gguf/bielik-krypto-q4_k_m.gguf 8080 32768

  Dlaczego to najlepsza droga:
    * --jinja bierze chat_template.jinja PROSTO z modelu (bez protez),
    * narzedzia: <tool_call>{"name":..,"arguments":..}</tool_call> w turze asystenta,
    * wyniki: <|im_start|>tool + "name=<tool> id=<call_id>" + tresc,
    * rozumowanie: </think> zostaje OTWARTE, wiec model mysli przed narzedziem,
    * endpoint OpenAI-compatible: http://127.0.0.1:8080/v1

>>> B) AWARYJNA: Ollama
--------------------------------------------------------------------------------
  ollama create bielik-krypto -f models/Modelfile.bielik-krypto
  ollama serve &
  ollama run bielik-krypto

  OGRANICZENIE: Ollama NIE MA funkcji toJson w szablonach (sprawdzone w binarke:
  0 wystapien), wiec schematy narzedzi sa renderowane tekstowo (nazwa + opis
  + parametry). Model dostanie opisy, ale nie pelny JSON Schema. Dlatego to
  tylko wariant awaryjny.


--------------------------------------------------------------------------------
KROK 4. PODLACZENIE CLINE (konsola)
--------------------------------------------------------------------------------
  Jedna komenda (NIE uruchamiaj, dopoki nie masz GGUF - nadpisze obecnego
  providera! Zeby wrocic: cline auth -p openrouter -k <twoj_klucz>):

    cline auth -p openai-compatible -k local \
        -m bielik-krypto -b http://127.0.0.1:8080/v1

  (flagi potwierdzone w apps/cli/src/commands/auth.ts:
   -p/--provider, -k/--apikey, -m/--modelid, -b/--baseurl)

  Cline wysyla narzedzia NATYWNIE (ClineTool = OpenAITool|AnthropicTool|GoogleTool),
  wiec llama-server dostaje je w polu "tools" i wklada do promptu przez --jinja.

  ZGODNOSC POTWIERDZONA 1:1: lekcje agentowe uzywaja dokladnie tych narzedzi,
  ktore ma Twoj Cline na Linuksie:
      ask_question, editor, fetch_web_content, read_files, run_commands,
      search_codebase


--------------------------------------------------------------------------------
KROK 5. TEST (bez Cline)
--------------------------------------------------------------------------------
  ./scripts/test_agent_toolcall.sh models/gguf/bielik-krypto-q4_k_m.gguf

  Skrypt: startuje serwer, czeka na /health, wysyla zapytanie z 2 narzedziami
  (run_commands, read_files) i sprawdza, czy odpowiedz ma <tool_call> albo
  tool_calls z API. Wynik: PASS / FAIL.


--------------------------------------------------------------------------------
CO JEST KRYTYCZNE, ZEBY TO DZIALALO (wnioski z analizy formatu)
--------------------------------------------------------------------------------
1. provider_system_prompt=False przy treningu - inaczej model uczy sie z zasadami
   Bielika (4,8k znakow), ktorych w Cline NIE MA. Wdrozone w scripts/train.py.
2. tools=... do apply_chat_template - model musi widziec definicje narzedzi
   w prompcie, tak jak zobaczy je w Cline. Wdrozone.
3. assistant_only_loss (--assistant-only-loss) - strata TYLKO na turach
   asystenta. Bez tego model uczy sie PRZEWIDYWAC wyniki narzedzi, czyli je
   zmyslac. Wdrozone (funkcja to_messages + flaga).
4. --max-seq 16384 - lekcje agentowe po renderze maja 6,6-10,0k tokenow
   (prompt Cline + opisy narzedzi + lekcja). Przy 4096 WSZYSTKIE by odpadly.
   Teraz --max-seq jest WYMAGANY, a przekroczenie daje glosny blad.
5. Bloki rozumowania - w realnej sesji Cline jest ~400 blokow thinking na
   ~391 wywolan narzedzi. Lekcje musza je miec (pole reasoning_content).
6. Tura <|im_start|>tool z "name=/id=" - bez tego model nie wie, KTORE narzedzie
   zwrocilo wynik (przy rownoleglych wywolaniach to konieczne).


--------------------------------------------------------------------------------
ZNANE OGRANICZENIA
--------------------------------------------------------------------------------
* Ollama: brak toJson -> schematy narzedzi tylko tekstowo (uzyj llama-server).
* apply_patch Cline wlacza tylko dla modeli z "gpt"/"codex" w nazwie - Bielik
  dostanie editor (tak jest dobrze).
* Windows/PowerShell: NIE DOTYCZY - Cline dziala na Linuksie, wiec lekcje
  nagrane w bashu sa zgodne bez zmian (narzedzia 1:1).
================================================================================
