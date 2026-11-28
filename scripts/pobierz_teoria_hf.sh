#!/bin/bash
# =============================================================================
#  pobierz_teoria_hf.sh -- datasety "teoria" z HuggingFace (matematyka,
#  blockchain, jezyk polski). Uzupelnia pobierz_datasety.sh.
#  Czeka, az zakoncza sie biezace pobierania "hf download", zeby nie dzielic
#  pasma i nie zapchac lacza.
#  Uzycie:  bash scripts/pobierz_teoria_hf.sh
# =============================================================================
source .venv/bin/activate 2>/dev/null || source "${VIRTUAL_ENV}/bin/activate" || exit 1
export HF_HUB_DISABLE_XET=1
export HF_HOME="$PWD/models/hf_cache"
D="$PWD/raw/hf"
mkdir -p "$D"

# --- Czekaj na obecne pobierania (np. ASSERT-KTH/DISL) ---
while pgrep -f 'hf download' >/dev/null 2>&1 || pgrep -f 'huggingface-cli download' >/dev/null 2>&1; do
  echo "[czekam] inne pobieranie hf trwa ($(date '+%H:%M:%S'))..."
  sleep 60
done

# Kolejnosc: male i najwazniejsze najpierw, giganty na koncu.
SETS=(
  "s3nh/alpaca-dolly-instruction-only-polish"        # JEZYK POLSKI (~0,01 GB)
  "ismailtasdelen/bitcoin-transaction-classification" # BTC transakcje (~0,01 GB)
  "purplesquirrelnetworks/blockchain-research-training" # on-chain BTC/Arweave/Solana
  "dkublockchain/FinML_Chain"                        # blockchain+finanse (~0,2 GB)
  "TIGER-Lab/MathInstruct"                           # matematyka: instrukcje CoT (~0,2 GB)
  "jponfiru/crypto-trading-bot-data"                 # OHLCV/cechy bota (~6,8 GB)
  "nvidia/OpenMathInstruct-2"                        # matematyka: instrukcje (~12,6 GB)
  "open-web-math/open-web-math"                      # korpus matematyczny (~27 GB)
)

for ds in "${SETS[@]}"; do
  out="$D/${ds//\//__}"
  echo "=== $ds -> $out ==="
  if [ -d "$out" ] && [ -n "$(ls -A "$out" 2>/dev/null)" ]; then
    echo "  [skip] juz jest"
    continue
  fi
  hf download "$ds" --repo-type dataset --local-dir "$out" 2>&1 | tail -3
  du -sh "$out" 2>/dev/null
done

echo
echo "=== GOTOWE (teoria) ==="
du -sh "$D"/* 2>/dev/null
