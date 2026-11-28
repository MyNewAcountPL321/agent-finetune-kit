=====================================================================
 01 - INSTALACJA SRODOWISKA (Windows 11 + RTX 4090)
=====================================================================
Najstabilniejsza droga: WSL2 (Ubuntu) z dostepem do karty NVIDIA.
Wszystkie komendy "bash" wpisujesz W TERMINALU UBUNTU (WSL), nie w CMD.
Twoje dyski Windows widac w WSL jako /mnt/d/ (np. /opt/agent-finetune).

---------------------------------------------------------------------
 KROK 1. Sterownik NVIDIA (Windows)
---------------------------------------------------------------------
 - Zaktualizuj sterownik GeForce/Studio do najnowszego (Windows).
 - NIE instaluj sterownika NVIDIA wewnatrz WSL - uzywa sterownika
   z Windows.
 - Sprawdz w PowerShell:   nvidia-smi
   Powinno pokazac RTX 4090 i 24 GB.

---------------------------------------------------------------------
 KROK 2. WSL2 + Ubuntu  (PowerShell jako Administrator)
---------------------------------------------------------------------
   wsl --install -d Ubuntu-24.04
 Zrestartuj komputer, uruchom "Ubuntu", ustaw uzytkownika i haslo.
 Sprawdz:   wsl -l -v     (VERSION ma byc 2)

 WAZNE - limity pamieci WSL. Domyslnie WSL bierze ~50% RAM. Dla
 treningu daj wiecej. Utworz plik  C:\Users\<TY>\.wslconfig :

   [wsl2]
   memory=48GB
   processors=24
   swap=32GB

 Potem w PowerShell:   wsl --shutdown   i uruchom Ubuntu ponownie.

---------------------------------------------------------------------
 KROK 3. Narzedzia w Ubuntu (WSL)
---------------------------------------------------------------------
   sudo apt update && sudo apt install -y build-essential git curl \
        python3.11 python3.11-venv python3-pip cmake pkg-config \
        libcurl4-openssl-dev jq nodejs npm
   nvidia-smi          # w WSL tez ma pokazac karte
 Jesli apt nie zna python3.11, uzyj python3 (3.10-3.12 jest OK).

 Dla CUDA toolkit (potrzebny do budowy llama.cpp z GPU):
   sudo apt install -y nvidia-cuda-toolkit
 (albo oficjalny pakiet "cuda-toolkit-12-x" z developer.nvidia.com/cuda-downloads
  -> Linux -> x86_64 -> WSL-Ubuntu).  Sprawdz:  nvcc --version

---------------------------------------------------------------------
 KROK 4. Srodowisko Pythona + Unsloth
---------------------------------------------------------------------
 TRZYMAJ PROJEKT NA DYSKU LINUKSOWYM dla szybkosci, a wyniki/kopie
 na D:. (Praca bezposrednio na /mnt/d jest wolna przy tysiacach
 malych plikow - np. przy klonowaniu repozytoriow.)

   mkdir -p ~/ai && cd ~/ai
   python3 -m venv venv
   source venv/bin/activate
   pip install --upgrade pip
   pip install torch --index-url https://download.pytorch.org/whl/cu124
   pip install unsloth
   pip install trl peft accelerate bitsandbytes datasets huggingface_hub

 Test, czy GPU widoczne:
   python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
 Ma wypisac:  True NVIDIA GeForce RTX 4090

 Jesli instalacja unsloth marudzi o wersje torch - zajrzyj do
 https://docs.unsloth.ai (sekcja Installation) po aktualna komende.
 Wersje bibliotek zmieniaja sie czesto; jesli cos sie wywala,
 skopiuj caly blad do rozmowy ze mna - rozwiazanie zwykle jest
 jednolinijkowe.

---------------------------------------------------------------------
 KROK 5. Hugging Face - dostep do Bielika (model jest "gated")
---------------------------------------------------------------------
 1. Zaloz konto: https://huggingface.co
 2. Wejdz na  https://huggingface.co/speakleash/Bielik-11B-v3.0-Instruct
    i zaakceptuj warunki dostepu (przycisk na stronie modelu).
 3. Settings -> Access Tokens -> utworz token typu "Read".
 4. W WSL:
       huggingface-cli login
    i wklej token. (Token to haslo - nie wklejaj go do czatow ani
    do plikow, ktore wrzucasz do internetu.)

 Ustaw katalog cache modeli na duzy dysk (model to ~22 GB w bf16):
   echo 'export HF_HOME=/opt/agent-finetune/models/hf_cache' >> ~/.bashrc
   source ~/.bashrc

 Wstepne pobranie modelu (opcjonalne, sprawdza dostep):
   huggingface-cli download speakleash/Bielik-11B-v3.0-Instruct

---------------------------------------------------------------------
 KROK 6. llama.cpp (do kwantyzacji i uruchamiania GGUF)
---------------------------------------------------------------------
   cd ~/ai
   git clone https://github.com/ggml-org/llama.cpp
   cd llama.cpp
   cmake -B build -DGGML_CUDA=ON
   cmake --build build --config Release -j 16
 Sprawdz:   ./build/bin/llama-cli --version

---------------------------------------------------------------------
 KROK 7. Co juz masz na komputerze
---------------------------------------------------------------------
 Widze u Ciebie foldery .ollama i .cline - czyli Ollama i Cline
 (rozszerzenie VS Code) prawdopodobnie juz sa. Nic nie musisz
 instalowac ponownie. Ollama dziala na Windows; WSL i Windows moga
 wspoldzielic pliki GGUF przez /mnt/d/...

---------------------------------------------------------------------
 KROK 8. Test "dymny" calej instalacji
---------------------------------------------------------------------
   cd ~/ai && source venv/bin/activate
   python - <<'EOF'
   from unsloth import FastLanguageModel
   m, t = FastLanguageModel.from_pretrained(
       "speakleash/Bielik-11B-v3.0-Instruct",
       max_seq_length=2048, load_in_4bit=True)
   print("OK, VRAM:", round(__import__('torch').cuda.memory_allocated()/1e9,1), "GB")
   EOF
 Oczekiwane: ~7-8 GB. Jesli to dziala - srodowisko gotowe.

 Typowe problemy:
  * "CUDA out of memory" przy tescie -> zamknij gry/przegladarke z GPU.
  * "gated repo / 401" -> nie zaakceptowales warunkow modelu albo
    zly token (krok 5).
  * Bardzo wolne klonowanie -> pracujesz na /mnt/d; przenies do ~/ai.
