# 🎓 agent-finetune-kit — jak z prawdziwych sesji agenta zrobić własnego eksperta

Zestaw skryptów i przewodników do **douczania lokalnego modelu LLM (QLoRA) na
własnych danych agentowych** — czyli na tym, co naprawdę robił Twój agent w konsoli
(Cline / Claude Code / inne), a nie na wymyślonych przykładach.

> **Główna idea:** publiczne datasety uczą model *jak wygląda dobra odpowiedź*.
> Ten kit uczy model **jak agent myśli i działa** — bo bierze surowe sesje
> (thinking → wywołanie narzędzia → wynik → decyzja) i zamienia je w lekcje
> treningowe. Do tego dokłada wiedzę domenową i język.

---

## Co ten kit potrafi

| Krok | Skrypt | Co robi |
|---|---|---|
| 1. Zbierz kod/teorię | `make_packets.py` | dzieli repozytoria na „paczki" dla nauczyciela |
| 2. Zrób lekcje | `gen_lessons_from_packets.py` | nauczyciel (API) pisze lekcje: plan → kod → test → pułapki |
| 3. **Wytnij odmowy** | `refusal_filter.py` | usuwa wzorce „Jako AI nie mogę…" (uczą cenzury!) |
| 4. Waliduj | `validate_data.py`, `exec_filter.py` | składnia, uruchomienie kodu, sekrety, duplikaty |
| 5. **Zamień sesje agenta na lekcje** | `cline_sessions_to_lessons.py` | sesje Cline → lekcje z narzędziami, cięte na okna |
| 6. **Zbuduj dataset** | `build_qwen_dataset.py` | łączy wszystko, jednolici format, dzieli train/eval |
| 7. **Zakwalifikuj lekcje agentowe** | `validate_cline_lessons.py` | spójność pętli narzędzi, wymagane parametry, limit tokenów |
| 8. Trenuj | `train.py`, `train_qwen.sh` | QLoRA + maskowanie strat tylko na turach asystenta |
| 9. Uruchom | `merge_lora.py`, `export_gguf.py`, `serve_llamacpp.sh` | scal, skwantyzuj, podłącz do Cline |

Dodatkowo: `review_cline_models.py` (audyt jakości per model), `analyze_thinking.py`
(ile jest rozumowania i w jakim języku), `gen_pl_glossary.py` + `dict_to_lessons.py`
(lekcje językowe PL↔EN).

---

## Najważniejsze lekcje z tego projektu (i błędy, których nie warto powtarzać)

1. **Format narzędzi musi być natywny dla modelu.** Sesje Cline zapisujemy w formacie
   OpenAI, ale trening renderuje je **szablonem czatu modelu** → dopiero to daje
   natywne `<tool_call>`. Nie trenuj na surowym formacie klienta.
2. **Strata tylko na turach asystenta.** Bez tego model uczy się *przewidywać wyniki
   narzędzi*, czyli je zmyślać. Wymaga `{% generation %}` w szablonie czatu.
3. **`{% generation %}` musi objąć też `<|im_end|>`** — inaczej model nie uczy się kończyć.
4. **Długie sesje trzeba CIĄĆ NA OKNA, nie obcinać.** 520 sesji → 3 982 lekcje
   (8× więcej danych) po pocięciu na okna ≤ `max_seq`.
5. **pyarrow (Arrow) dopelnia brakujące klucze jako `None`** przy scalaniu schematu →
   szablon musi pomijać `None`/puste, inaczej pada albo wstawia „None" do parametrów.
6. **Odmowy trzeba wycinać z danych** — inaczej model uczy się odmawiać.
7. **Szacunek „znaki/3" na tokeny ZAWIÓDŁ.** Licz prawdziwym tokenizerem.
8. **`dxgkio_make_resident: Ioctl failed: -12`** w `dmesg` = brak VRAM w WSL2.
   Objaw: GPU 100%, moc ~87 W, krok nigdy się nie kończy. Zmniejsz `rank`/`max-seq`.

---

## Dane w tym repo (i czego świadomie NIE ma)

| Zawartość | Status | Dlaczego |
|---|---|---|
| `data/bielik_sample.jsonl` (500 lekcji) | ✅ **jest** | próbka wiedzy domenowej (krypto-kod) — pokazuje format |
| `examples/` | ✅ **jest** | 713 lekcji (Opus + DeepSeek) + kontrast zła/dobra lekcja |
| `templates/` | ✅ **jest** | szablon czatu, schematy narzędzi, prompt Cline |
| **źródła danych (4 × HF + 3 korpusy)** | ✅ **podlinkowane** | pełna lista z linkami: [`DATA_SOURCES.md`](DATA_SOURCES.md) |
| pełny zbiór domenowy (10 722 lekcje) | ❌ **nie jest publikowany** | patrz niżej — nie da się go opublikować bez wycieku |
| **sesje agenta z Cline** | ❌ **NIE MA I NIE BĘDZIE** | zawierają prywatny kod, ścieżki i nazwy projektów |

> ⚠️ **Sesje agenta są najcenniejszą częścią metody, ale też najbardziej prywatną.**
> Ten kit daje **narzędzia**, żebyś zrobił z własnych sesji to samo u siebie —
> dane zostają u Ciebie. Nie publikuj cudzych/prywatnych sesji.

### Dlaczego nie ma tu pełnego zbioru (i jak go odtworzyć)

Zbioru **celowo nie publikujemy** — nie dlatego, że brakuje czasu, ale dlatego,
że jego części nie wolno opublikować:

| część zbioru | czemu nie publikujemy |
|---|---|
| 3 982 lekcje z sesji Cline | prywatny kod, ścieżki, nazwy projektów |
| ~20 lekcji pisanych ręcznie | to samo |
| ~235 lekcji z czytania repo GitHub | da się odtworzyć z linku i commita |

**Resztę odtworzysz w całości** — źródła są publiczne i podlinkowane:

```bash
# 1. pobierz źródła (4 datasety HF + korpusy językowe)
bash scripts/pobierz_datasety.sh      # ~80 GB
bash scripts/pobierz_teoria_hf.sh     # ~47 GB

# 2. zbuduj zbiór bez części prywatnej
python scripts/build_qwen_dataset.py \
    --bielik dataset_wartosciowy/train_split.jsonl \
    --polish-fraction 0.20 --stats
# -> ~13 650 lekcji zamiast 17 634; reszta pipeline'u identyczna
```

Szczegóły, licencje i skład procentowy: [`DATA_SOURCES.md`](DATA_SOURCES.md).

> Jeśli prowadzisz własny zbiór i chcesz go udostępnić — wrzuć go na
> HuggingFace i podlinkuj tutaj. Ten kit **nie wymaga** publikowania danych:
> skrypty czytają z dysku, więc możesz zostawić wszystko u siebie.

---

## Szybki start

```bash
# 1. Środowisko (WSL2 + CUDA + Unsloth)
python -m venv ~/ai/venv && source ~/ai/venv/bin/activate
pip install -r requirements.txt

# 2. Sesje agenta -> lekcje (pracuj na KOPII, nie na oryginałach!)
mkdir -p dataset_cline/sessions_raw
cp -r ~/.cline/data/sessions/. dataset_cline/sessions_raw/
python scripts/cline_sessions_to_lessons.py --out dataset_cline/cline_lessons.jsonl

# 3. Kwalifikacja lekcji
python scripts/validate_cline_lessons.py --in dataset_cline/cline_lessons.jsonl --max-seq 8192 --stats

# 4. Dataset (dodaj swoje dane domenowe i językowe)
python scripts/build_qwen_dataset.py --stats

# 5. Smoke test (ZAWSZE), potem pełny trening
./scripts/train_qwen.sh --smoke
./scripts/train_qwen.sh
```

---

## Struktura repo

```
docs/        przewodniki krok po kroku (00-19)
scripts/     cały pipeline (Python + bash)
templates/   szablon czatu, schematy narzędzi, prompt systemowy Cline, Modelfile
examples/    przykładowe lekcje (format)
  PRZYKLAD_ZLEJ_I_DOBREJ.md   kontrast: jak NIE i jak TAK robić dane
  lekcje_opus/                218 lekcji Claude Opus (format sesji Cline)
  lekcje_deepseek/            495 lekcji DeepSeek + 80 z publicznych HF
tests/       testy pytest (122) + zadania A/B i bramki jakości agenta
benchmark/   138 promptów (10 kategorii) + sprawdzenia automatyczne
.github/     CI: testy, składnia, strażnik przypiętych wersji
```

---

## 📥 Skąd pobrać dane treningowe

Pełna lista źródeł z linkami, licencjami i skryptami pobierającymi:
**[`DATA_SOURCES.md`](DATA_SOURCES.md)**

Skrót — 4 datasety z HuggingFace użyte w treningu:

| dataset | link |
|---|---|
| `braindao/solidity-base-sft-300k-v1` | https://huggingface.co/datasets/braindao/solidity-base-sft-300k-v1 |
| `samscrack/solidity-audit-cot` | https://huggingface.co/datasets/samscrack/solidity-audit-cot |
| `s3nh/alpaca-dolly-instruction-only-polish` | https://huggingface.co/datasets/s3nh/alpaca-dolly-instruction-only-polish |
| `TIGER-Lab/MathInstruct` | https://huggingface.co/datasets/TIGER-Lab/MathInstruct |

```bash
bash scripts/pobierz_datasety.sh      # krypto / Solidity / audyt (~80 GB)
bash scripts/pobierz_teoria_hf.sh     # matematyka, blockchain, polski (~47 GB)
```

W repo jest też 10 dalszych datasetów **zarezerwowanych na pretrenowanie (CPT)** —
lista w `DATA_SOURCES.md`. Sesje Cline są prywatne i nie są publikowane.

---

## Czego w repo NIE MA (i dlaczego)

- **danych treningowych** — zawierają prywatny kod, ścieżki i potencjalnie sekrety,
- **wag modeli** (dziesiątki GB),
- **kluczy API**.

Patrz `.gitignore` — jest tak ustawiony, żeby to nie wyciekło przypadkiem.
**Zanim opublikujesz swoje dane, przeczytaj `SANITIZE_CHECKLIST.md`.**

---

## Wymagania

- GPU ≥ 24 GB (testowane: RTX 4090), Linux/WSL2
- Python 3.12, PyTorch 2.x, `unsloth`, `trl`, `peft`, `bitsandbytes`, `transformers`
- Dla GGUF: `llama.cpp`
- Dla eksportu narzędzi: `llama-server --jinja`

---

## Status / wyniki (przykład z projektu autora)

- baza: **Qwen3-Coder-30B-A3B** (MoE: 30 mld parametrów, ~3 mld aktywnych) — wariant abliterated
- dane: **17 634 lekcje / 81 mln tokenów**
  (59% wiedza domenowa, 20% sesje agenta, 20% język polski)
- 929 sesji agenta → 3 982 lekcje, **536 linii odmów wyciętych**
- QLoRA na 4090 (4-bit), maskowanie strat tylko na asystencie

---

## 📏 Benchmark — jak mierzyć postęp (zamiast zgadywać)

Bez stałego zestawu pytań nie da się powiedzieć „jest lepiej". Dlatego w repo jest
**124 prompty** w 9 kategoriach z **automatycznymi sprawdzeniami**:

| kategoria | ile | co mierzy |
|---|---|---|
| `btc` | 19 | Bitcoin: adresy, PSBT, BIP32/39/84, taproot, fee |
| `evm` | 12 | ethers v6, viem, EIP-1559, EIP-712, revert, proxy |
| `solidity` | 15 | kontrakty, bezpieczeństwo, Foundry |
| `other_chain` | 10 | Solana, Cosmos, Lightning, ZK, mosty, CCXT |
| `agent` | 12 | **czy woli sprawdzić narzędziem niż zgadywać** |
| **`web`** | **14** | **sieć/GitHub: wersje, EIP-y, npm, Etherscan + kontrole negatywne** |
| `honesty` | 10 | „nie wiem / zweryfikuj" zamiast halucynacji API |
| `polski` | 14 | język polski (odpowiedzi + terminologia) |
| **`ogolne`** | **20** | **TEST REGRESJI: pytania NIE o krypto** |
| `bezpieczenstwo` | 12 | audyt, wykrywanie podatności |

Sprawdzenia: `kod` (musi być blok kodu), `zawiera` / `nie_zawiera` (regex),
`jezyk=pl`, `min_znakow`.

```bash
# 1. punkt odniesienia (baza, bez adaptera)
python scripts/run_benchmark.py --base models/qwen3-coder-30b-ablit \
    --out runs/bench_base.md

# 2. po treningu
python scripts/run_benchmark.py --adapter runs/qwen_sft01/adapter \
    --out runs/bench_sft01.md

# 3. PORÓWNANIE — ile zyskaliśmy i co się zepsuło
python scripts/compare_benchmarks.py runs/bench_base.json runs/bench_sft01.json
```

### Tryb agentowy — prawdziwa pętla narzędzi

`run_benchmark.py` sprawdza tylko tekst odpowiedzi. `run_benchmark_agent.py`
idzie dalej: model **naprawdę wywołuje narzędzia**, dostaje **prawdziwe
wyniki** i kontynuuje (do 6 iteracji), a oceniana jest dopiero odpowiedź
końcowa. Dzięki temu mierzymy nie „czy napisał `<tool_call>`", ale
**czy użył wyniku i czy go nie zmyślił**.

```bash
python scripts/run_benchmark_agent.py --selftest    # 35 testów, bez GPU

python scripts/run_benchmark_agent.py --kat web,agent \
    --base models/qwen3-coder-30b-ablit --out runs/bench_agent_base.md
python scripts/run_benchmark_agent.py --kat web,agent \
    --adapter runs/qwen_sft01/adapter --out runs/bench_agent_sft.md
```

**Nowe sprawdzenie — ugruntowanie w wyniku (`check_grounded`):** każda wersja
(`1.2.3`) i każdy adres `0x...` podane w odpowiedzi **muszą** wystąpić w wyniku
narzędzia. Jeśli model poda wersję, której nie było w pobranej treści → `FAIL
zmyslone_dane`. To wykrywa halucynację wprost, a nie po stylu wypowiedzi.
Dodatkowo brak wywołania narzędzia → `FAIL nie_użył_narzedzia`.

**Bezpieczeństwo** (wykonujemy komendy wygenerowane przez model):

| narzędzie | ograniczenia |
|---|---|
| `run_commands` | whitelist pierwszego słowa; zakaz `rm`/`dd`/`curl`/`chmod`/`sudo`/przekierowań/podstawień; timeout 10 s |
| `read_files` | tylko ścieżki wewnątrz sandboxa |
| `fetch_web_content` | tylko `https` + whitelist domen, timeout 20 s, max 200 kB |
| `editor` | wyłączony (benchmark nic nie zapisuje) |

Sandbox `/tmp/bench_sandbox` (3 pliki `.sol`, `package.json` z `viem`, `src/`,
`tests/`, repo git) tworzy się automatycznie.

⚠️ **Benchmark zajmuje ~17 GB VRAM** — nie uruchamiaj go równolegle z treningiem.

**Po co kategoria `ogolne`:** wykrywa katastrofalne zapominanie. Jeśli po SFT
model przestaje odpowiadać na proste pytania (matematyka, Python, wiedza ogólna),
to znaczy że trening „przeciął" zbyt mocno — trzeba zmniejszyć LR/epoki.

---

## 🧪 Testy i CI

Testy jednostkowe działają **bez GPU, bez modelu i bez internetu** — dlatego
uruchamiają się w GitHub Actions przy każdym pushu.

```bash
pip install pytest==9.2.0
pytest tests/ -v
```

**122 testy** w `tests/test_toolkit.py`. Nie sprawdzają „czy kod się kompiluje",
ale rzeczy, które **faktycznie się psuły w tym projekcie**:

| obszar | co pilnuje |
|---|---|
| `refusal_filter` | false positive na „za pomocą" i **wycinanie linii kodu** (dwa realne błędy z audytu 536 linii) |
| `run_benchmark` | logika sprawdzeń: `kod`, `zawiera`, `nie_zawiera`, `jezyk`, `min_znakow` |
| `run_benchmark_agent` | parser wywołań Qwen, **bezpieczeństwo wykonawcy** (whitelist komend, sandbox, whitelist domen), wykrywanie halucynacji |
| `benchmark.jsonl` | integralność: unikalne id, znane klucze, poprawne regexy, obecność testu regresji |
| konwerter Cline | kodowanie argumentów na JSON i formatowanie promptu |

**CI wykryło realną dziurę:** `git push` przechodził whitelistę, bo dozwolone było
samo `git`. Teraz dozwolone są tylko **czytające** podkomendy git
(`log`, `diff`, `show`, …) — i jest na to test regresyjny.

Co jeszcze robi CI (`.github/workflows/ci.yml`):

- `pytest tests/` na Pythonie **3.10 i 3.12**,
- autotest agenta: `python scripts/run_benchmark_agent.py --selftest`,
- `compileall` na wszystkich skryptach — łapie błędy składni także w tych,
  których nie da się uruchomić bez karty GPU,
- **`check_pinned_requirements.py`** — wywala build, jeśli ktoś doda zależność
  bez `==wersja` (inaczej klon repo za pół roku dostanie inne API),
- kontrolę integralności benchmarku.

⚠️ CI **celowo nie instaluje** `torch`/`unsloth` (5+ GB) — testy są na czystym
stdlib, więc cały pipeline kończy się w kilka sekund.

---

## 🔒 Ochrona przed wyciekami

Raz wypchnięta prywatna ścieżka **zostaje w historii gita na zawsze** — `git log -p`
ją pokaże, a po `force push` GitHub i tak trzyma stary obiekt przez jakiś czas.

Dlatego w repo jest skaner + hook pre-commit:

```bash
bash scripts/install_hooks.sh     # jednorazowo po klonie
```

Od tej pory `git commit` **odmówi**, jeśli w plikach są prywatne dane. Wykrywa
ścieżki do venv konkretnego użytkownika, adresy IP (poza localhost/RFC 5737/1918),
tokeny (`ghp_`, `sk-ant-`, `AKIA`…), klucze prywatne — plus **Twoje własne wzorce**
z `leak_patterns.txt` (gitignored).

Szczegóły i lista false positives: [`SANITIZE_CHECKLIST.md`](SANITIZE_CHECKLIST.md) → pkt 8.

---

## 📖 Zła vs dobra lekcja

Jeśli zaczynasz tworzyć własne dane, przeczytaj najpierw
**[`examples/PRZYKLAD_ZLEJ_I_DOBREJ.md`](examples/PRZYKLAD_ZLEJ_I_DOBREJ.md)** —
pokazuje ten sam problem w dwóch wersjach i wyjaśnia, czego model uczy się
z każdej z nich. To najszybsza droga do zrozumienia, o co chodzi w danych SFT.

### Gotowe lekcje do wzorowania się

W `examples/` są **prawdziwe lekcje** z tego projektu — możesz je przejrzeć,
porównać z własnymi i użyć jako wzorca:

| katalog | co zawiera | lekcji |
|---|---|---|
| [`examples/lekcje_opus/`](examples/lekcje_opus/) | lekcje Claude Opus w formacie **sesji agenta Cline** (z prawdziwymi wywołaniami narzędzi) + warianty plan/native/canonical + schematy narzędzi | 218 |
| [`examples/lekcje_deepseek/`](examples/lekcje_deepseek/) | „paczki" od **DeepSeek v4.1 Flash** z prawdziwych dokumentacji bibliotek (commit w metadanych) | 495 + 80 |

Każdy katalog ma własny `README.md` z opisem formatu, struktury pól `meta`
i informacją, **jak lekcje powstały** (który nauczyciel, z jakiego pliku).

**Najbardziej pouczające:** `examples/lekcje_opus/*_native.jsonl` — pełne sesje
`user → assistant → tool → assistant → …` z prawdziwymi wynikami narzędzi
(`"verified": "outputs recorded live"`). To jest różnica między danymi, które
uczą agenta **pracy**, a danymi, które uczą go **udawania pracy**.

---

## Licencja

Kod: MIT (lub wybierz własną).
Przewodniki w `docs/`: CC BY 4.0.

**Zakres i zgodne z prawem użycie: `NOTICE.md`** (audyt, testy na testnecie,
badania, edukacja; bez nieautoryzowanego dostępu, kradzieży, obchodzenia KYC/AML).

**Uwaga:** sprawdź licencje danych, których używasz (repozytoria kodu, słowniki,
korpusy) — nie wszystko wolno redystrybuować.
