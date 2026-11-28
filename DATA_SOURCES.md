# Źródła danych — skąd pobrać

Ten plik mówi **dokładnie**, skąd pochodzi każda lekcja w datasecie treningowym,
żebyś mógł odtworzyć zbiór od zera. Wszystko poza sesjami Cline jest publiczne.

> Skrypt pobierający: [`scripts/pobierz_datasety.sh`](scripts/pobierz_datasety.sh)
> + [`scripts/pobierz_teoria_hf.sh`](scripts/pobierz_teoria_hf.sh)
> (14 datasetów, ~120 GB). Do samego SFT użyto **4** z nich — reszta jest
> zarezerwowana na dalsze pretrenowanie (CPT).

---

## 1. Datasety z HuggingFace — UŻYTE w treningu

| dataset | link | rola |
|---|---|---|
| `braindao/solidity-base-sft-300k-v1` | https://huggingface.co/datasets/braindao/solidity-base-sft-300k-v1 | 300k przykładów SFT Solidity → **największe źródło kodu** |
| `samscrack/solidity-audit-cot` | https://huggingface.co/datasets/samscrack/solidity-audit-cot | audyt z chain-of-thought (generowany Claude Opus) |
| `s3nh/alpaca-dolly-instruction-only-polish` | https://huggingface.co/datasets/s3nh/alpaca-dolly-instruction-only-polish | **język polski** — żeby model nie zapomniał PL |
| `TIGER-Lab/MathInstruct` | https://huggingface.co/datasets/TIGER-Lab/MathInstruct | matematyka CoT (pod obliczenia krypto: fee, nonce, gas) |

```bash
# pobranie (wymaga: pip install huggingface_hub)
export HF_HUB_DISABLE_XET=1
hf download braindao/solidity-base-sft-300k-v1 --repo-type dataset --local-dir raw/hf/braindao__solidity-base-sft-300k-v1
hf download samscrack/solidity-audit-cot         --repo-type dataset --local-dir raw/hf/samscrack__solidity-audit-cot
hf download s3nh/alpaca-dolly-instruction-only-polish --repo-type dataset --local-dir raw/hf/s3nh__alpaca-dolly-instruction-only-polish
hf download TIGER-Lab/MathInstruct               --repo-type dataset --local-dir raw/hf/TIGER-Lab__MathInstruct

# konwersja na lekcje (limity jak w oryginale)
python scripts/make_lessons_from_datasets.py --raw raw/hf \
    --cap-braindao 20000 --cap-samscrack 0 --cap-alpaca 15000 --cap-math 10000
```

## 2. Datasety z HuggingFace — pobrane, zarezerwowane na CPT

Surowego kodu **nie wrzucamy do SFT** (zbyt dużo, zdominowałby styl odpowiedzi).
To materiał na dalsze pretrenowanie:

| dataset | link | rozmiar |
|---|---|---|
| `ASSERT-KTH/DISL` | https://huggingface.co/datasets/ASSERT-KTH/DISL | ~57 GB, największy zbiór zweryfikowanych kontraktów |
| `andstor/smart_contracts` | https://huggingface.co/datasets/andstor/smart_contracts | ~16 GB, zweryfikowane kontrakty ETH |
| `KrzysztofFonal/yulcode` | https://huggingface.co/datasets/KrzysztofFonal/yulcode | ~348k przykładów Yul (EVM) |
| `YosepMulia/web3-llm-instructions` | https://huggingface.co/datasets/YosepMulia/web3-llm-instructions | instrukcje Web3/DeFi/NFT |
| `nvidia/OpenMathInstruct-2` | https://huggingface.co/datasets/nvidia/OpenMathInstruct-2 | ~12,6 GB, instrukcje matematyczne |
| `open-web-math/open-web-math` | https://huggingface.co/datasets/open-web-math/open-web-math | ~27 GB, korpus matematyczny |
| `dkublockchain/FinML_Chain` | https://huggingface.co/datasets/dkublockchain/FinML_Chain | blockchain + finanse |
| `jponfiru/crypto-trading-bot-data` | https://huggingface.co/datasets/jponfiru/crypto-trading-bot-data | ~6,8 GB, OHLCV + cechy techniczne |
| `purplesquirrelnetworks/blockchain-research-training` | https://huggingface.co/datasets/purplesquirrelnetworks/blockchain-research-training | on-chain BTC/Arweave/Solana |
| `ismailtasdelen/bitcoin-transaction-classification` | https://huggingface.co/datasets/ismailtasdelen/bitcoin-transaction-classification | 500 transakcji BTC z etykietami |

## 3. Korpusy językowe (polski)

| źródło | link | co daje |
|---|---|---|
| **OPUS-Tatoeba** v2023-04-12 | https://object.pouta.csc.fi/OPUS-Tatoeba/v2023-04-12/moses/en-pl.txt.zip | 55 930 par zdań EN↔PL (naturalne zdania) |
| **kaikki.org** (Wiktionary) | https://kaikki.org/dictionary/Polish/kaikki.org-dictionary-Polish.jsonl | 897 MB — pobierany **wycinek** (`curl -r 0-125000000`) |
| **pl-ds-dict** | https://github.com/pl-ds-dict/pl-ds-dict.github.com (branch `source`, `content/dict_entries/*.md`) | słownik EN→PL terminów Data Science |

Konwersja: [`scripts/dict_to_lessons.py`](scripts/dict_to_lessons.py)

```bash
python scripts/dict_to_lessons.py --tatoeba-dir data_pl \
    --kaikki data_pl/kaikki_pl_part.jsonl \
    --ds-dir data_pl/pl-ds-dict \
    --out dataset_cline/pl_dict.jsonl --stats
```

## 4. Kod źródłowy z GitHuba (lekcje „przeczytaj i wyjaśnij")

Repozytoria użyte jako materiał do lekcji o czytaniu cudzego kodu:

| repo | link |
|---|---|
| `ethers-io/ethers.js` | https://github.com/ethers-io/ethers.js |
| `wevm/viem` | https://github.com/wevm/viem |
| `bitcoinjs/bitcoinjs-lib` | https://github.com/bitcoinjs/bitcoinjs-lib |
| `ccxt/ccxt` | https://github.com/ccxt/ccxt |
| `coral-xyz/anchor` | https://github.com/coral-xyz/anchor |
| `AmbireTech/ambire-common` | https://github.com/AmbireTech/ambire-common |
| `ACINQ/phoenix` | https://github.com/ACINQ/phoenix |
| `paulmillr/scure-bip39` | https://github.com/paulmillr/scure-bip39 |

## 5. Modele (baza i nauczyciel)

| model | link |
|---|---|
| Qwen3-Coder-30B-A3B (baza) | https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct |
| Bielik-11B-v3.0-Instruct | https://huggingface.co/speakleash/Bielik-11B-v3.0-Instruct |
| Bielik GGUF | https://huggingface.co/speakleash/Bielik-11B-v3.0-Instruct-GGUF |

## 6. ⚠️ Dane, których NIE publikujemy

**Archiwum sesji Cline** (3 982 lekcje, 22,6% zbioru) — prywatne. Zawiera
ścieżki, nazwy projektów i historię pracy. Zostało użyte tylko lokalnie i
**nie jest** częścią tego repozytorium.

---

## Skład finalnego datasetu (`qwen_train.jsonl`, 17 634 lekcje)

| źródło | plik | lekcji | udział |
|---|---|---|---|
| Bielik `train_split` | `dataset_wartosciowy/train_split.jsonl` | 10 722 | 60,8% |
| Cline (prywatne) | `dataset_cline/cline_lessons.jsonl` | 3 982 | 22,6% |
| polski — słowniki (priorytet 60%) | `pl_dict` + `pl_glossary` | ~2 300 | 13,0% |
| polski — reszta | `04_polski` + `extra/general_pl` | ~1 200 | 7,0% |
| round 2 | `dataset_wartosciowy/round2_train.jsonl` | 871 | 4,9% |

Budżet polskiego jest wymuszany proporcjonalnie (`--polish-fraction 0.20`),
a w jego obrębie **60% dostają słowniki** (`--polish-priority-share 0.6`),
bo to one uczą *odpowiadać* po polsku — nie tylko rozumieć.

### Skład źródła „Bielik" (`train_split.jsonl`)

| źródło | lekcji |
|---|---|
| `braindao/solidity-base-sft-300k-v1` | 8 973 |
| `samscrack/solidity-audit-cot` | 1 000 |
| `s3nh/alpaca-dolly-instruction-only-polish` | 493 |
| repozytoria GitHub (tabela wyżej) | ~235 |
| lekcje pisane ręcznie (prywatne) | ~20 |

---

## Odtworzenie od zera

```bash
# 1. pobierz datasety
bash scripts/pobierz_datasety.sh      # krypto/Solidity/audyt
bash scripts/pobierz_teoria_hf.sh     # matematyka, blockchain, polski

# 2. konwersja HF -> lekcje
python scripts/make_lessons_from_datasets.py --raw raw/hf \
    --cap-braindao 20000 --cap-samscrack 0 --cap-alpaca 15000 --cap-math 10000
python scripts/dict_to_lessons.py --tatoeba-dir data_pl \
    --kaikki data_pl/kaikki_pl_part.jsonl --ds-dir data_pl/pl-ds-dict \
    --out dataset_cline/pl_dict.jsonl --stats
python scripts/gen_pl_glossary.py --out dataset_cline/pl_glossary.jsonl --stats

# 3. zbuduj finalny dataset (bez sesji Cline - te masz tylko Ty)
python scripts/build_qwen_dataset.py \
    --bielik dataset_wartosciowy/train_split.jsonl \
    --bielik-round2 dataset_wartosciowy/round2_train.jsonl \
    --polish-fraction 0.20 --stats
```

Bez kroku „Cline" dostaniesz ~13 650 lekcji zamiast 17 634 — reszta pipeline'u
zadziała identycznie.

---

## Licencje — sprawdź przed użyciem komercyjnym

| źródło | licencja |
|---|---|
| `braindao/solidity-base-sft-300k-v1` | patrz karta datasetu |
| `samscrack/solidity-audit-cot` | patrz karta datasetu |
| `s3nh/alpaca-dolly-instruction-only-polish` | pochodna Alpaca/Dolly — **sprawdź** |
| `TIGER-Lab/MathInstruct` | pochodna zbiorów akademickich — **sprawdź** |
| OPUS-Tatoeba | CC BY 2.0 FR |
| kaikki.org (Wiktionary) | CC BY-SA 3.0 / GFDL |
| pl-ds-dict | patrz repozytorium |
| Qwen3-Coder (baza) | Apache 2.0 |

Szczegóły i zastrzeżenia: [NOTICE.md](NOTICE.md).
