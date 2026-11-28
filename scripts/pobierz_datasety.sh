#!/bin/bash
# =============================================================================
#  pobierz_datasety.sh -- surowe dane do nauki (HuggingFace)
#  Kolejnosc: najpierw INSTRUKCYJNE/CoT (od razu uzyteczne do SFT),
#             na koncu giganty surowego kodu (DISL ~57 GB, smart_contracts ~16 GB).
#  Uzycie:  bash scripts/pobierz_datasety.sh
# =============================================================================
source .venv/bin/activate 2>/dev/null || source "${VIRTUAL_ENV}/bin/activate" || exit 1
export HF_HUB_DISABLE_XET=1
export HF_HOME="$PWD/models/hf_cache"
D="$PWD/raw/hf"
mkdir -p "$D"

# od najwazniejszych (instrukcje + chain-of-thought + audyt)
SETS=(
  "YosepMulia/web3-llm-instructions"          # instrukcje Web3/DeFi/NFT
  "samscrack/solidity-audit-cot"              # audyt z chain-of-thought (Claude Opus)
  "braindao/solidity-base-sft-300k-v1"        # 300k przykladow SFT Solidity
  "KrzysztofFonal/yulcode"                    # 348k przykladow Yul (EVM)
  "andstor/smart_contracts"                   # zweryfikowane kontrakty ETH
  "ASSERT-KTH/DISL"                           # najwiekszy zbior kontraktow (57 GB)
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
echo "=== GOTOWE ==="
du -sh "$D"/* 2>/dev/null
