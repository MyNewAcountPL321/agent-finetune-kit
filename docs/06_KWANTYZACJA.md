=====================================================================
 06 - EKSPORT DO GGUF, URUCHOMIENIE, PRACA JAK Z CLAUDE'EM
=====================================================================

---------------------------------------------------------------------
 KROK 1. Eksport (scalenie adaptera + kwantyzacja)
---------------------------------------------------------------------
 W WSL, w venv:
   python /opt/agent-finetune/scripts/export_gguf.py \
       --adapter /opt/agent-finetune/runs/run01/adapter \
       --out /opt/agent-finetune/models/bielik-krypto-run01 \
       --quant q4_k_m --quant q8_0
 Rozmiary (ok.): Q4_K_M ~7 GB, Q8_0 ~12 GB.
   Q4_K_M - szybki, minimalna strata jakosci, duzo wolnego VRAM
            na dlugi kontekst.
   Q8_0   - prawie bez straty; mieszczisz sie w 24 GB z zapasem.
            Do codziennej pracy z kodem polecam Q8_0 (mniej bledow
            w skladni niz przy 4-bit).

 DROGA RECZNA (gdy Unsloth wyeksportuje cos nie tak):
   1) scalony model 16-bit:
        python scripts/export_gguf.py --adapter ... --out ... --merged16
      (zapisze .../merged16 z plikami safetensors)
   2) konwersja i kwantyzacja w llama.cpp:
        cd ~/ai/llama.cpp
        python convert_hf_to_gguf.py /opt/agent-finetune/models/<nazwa>/merged16 \
            --outfile /opt/agent-finetune/models/<nazwa>/model-f16.gguf --outtype f16
        ./build/bin/llama-quantize model-f16.gguf model-Q8_0.gguf Q8_0
        ./build/bin/llama-quantize model-f16.gguf model-Q4_K_M.gguf Q4_K_M

---------------------------------------------------------------------
 KROK 2. Ollama (Windows)
---------------------------------------------------------------------
 Ollama potrzebuje pliku Modelfile. NAJWAZNIEJSZE: szablon czatu
 (TEMPLATE) musi byc taki sam jak przy treningu. Najlatwiej wziac
 go z oficjalnego GGUF Bielika:
   ollama pull hf.co/speakleash/Bielik-11B-v3.0-Instruct-GGUF:Q4_K_M
   ollama show --modelfile hf.co/speakleash/Bielik-11B-v3.0-Instruct-GGUF:Q4_K_M
 Skopiuj z wyniku linie TEMPLATE """...""" oraz PARAMETER stop ...
 do swojego Modelfile (wzor: scripts\Modelfile.example), a w
 linii FROM wpisz sciezke do swojego .gguf, np.:
   FROM /opt/agent-finetune/models/bielik-krypto-run01/gguf_q8_0/model-Q8_0.gguf
 Potem (PowerShell):
   ollama create bielik-krypto -f /opt/agent-finetune\scripts\Modelfile.example
   ollama run bielik-krypto
 Test: napisz po polsku niechlujne polecenie, np. "zrob portfel btc
 z mnemonikiem i pokaz adresy segwit". Powinien odpowiedziec
 szkieletem "## Zrozumienie ...".

 Gdy odpowiedzi sa dziwne/urwane/z powtorzeniami -> prawie zawsze
 zly TEMPLATE lub zle znaczniki stop. Porownaj z oficjalnym.

 Kontekst: w Modelfile ustaw  PARAMETER num_ctx 8192  (lub wiecej;
 przy Q4_K_M na 4090 spokojnie 16-32k - sprawdz maksimum modelu w
 config.json: max_position_embeddings).

---------------------------------------------------------------------
 KROK 3. Praca "jak z Claude'em": agent kodowy
---------------------------------------------------------------------
 Ollama daje model. Zeby model wykonywal prace (czytal pliki, pisal,
 uruchamial komendy), potrzebujesz agenta na wierzchu:
   * Cline (rozszerzenie VS Code) - masz folder .cline, wiec juz jest.
     Ustawienia: Provider = Ollama, URL = http://localhost:11434,
     Model = bielik-krypto. Context window = tyle co num_ctx.
   * Roo Code / Continue - podobnie.
   * opencode lub Qwen Code w terminalu - tez wspieraja Ollame.
 UWAGA REALISTYCZNA: agenty wymagaja od modelu wywolywania narzedzi
 w scislym formacie (XML/JSON). Bielik nie byl pod to trenowany,
 wiec na poczatku moze gubic format. Dwie drogi:
   (a) Rob "chat + kopiuj kod" (dziala od razu, dobry na start),
   (b) Dolej do danych lekcje w formacie Twojego agenta: przejmij
       log kilku udanych sesji Cline z Claude'em/Qwenem (kto
       zrobil co, w jakim formacie wolal narzedzia) i zrob z nich
       lekcje "agent". To kolejny typ danych (zapytaj - przygotuje
       Ci prompt dla nauczyciela pod format Twojego agenta).

---------------------------------------------------------------------
 KROK 4. RAG: aktualna dokumentacja w kontekscie (duzy skok jakosci)
---------------------------------------------------------------------
 Douczony model zna wzorce, ale bywa niepewny co do dokladnych
 sygnatur i wersji API. Rozwiazanie: przed pytaniem wklej mu
 odpowiedni fragment aktualnej dokumentacji/kodu (z sklonowanych
 repozytoriow). Najprostsza wersja: w Cline dodaj plik z docs do
 kontekstu. Wersja zautomatyzowana: lokalny indeks (np. Chroma/
 LanceDB + embedding) po raw\ - model dostaje 3-5 najtrafniejszych
 fragmentow do kazdego pytania. Moge napisac taki skrypt jako
 nastepny krok. Efekt: model wie "co teraz naprawde jest w
 ethers v6", zamiast pamietac mgliscie.

---------------------------------------------------------------------
 PORZADEK W MODELACH
---------------------------------------------------------------------
 /opt/agent-finetune\models\
    hf_cache\                     (pobrane wagi Bielika)
    bielik-krypto-run01\...       (eksporty)
 Nazywaj eksporty numerem rundy. Zachowuj adaptery (runs\*\adapter) -
 sa male i pozwalaja wrocic lub wznowic.
