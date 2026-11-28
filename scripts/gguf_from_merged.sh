#!/usr/bin/env bash
# Konwersja scalonego modelu 16-bit -> GGUF -> kwantyzacja -> import do Ollama.
#
# Uzycie:
#   ./scripts/gguf_from_merged.sh models/bielik-krypto-merged16 bielik-krypto q4_k_m
#
# Wymaga: /home/user/ai/llama.cpp/build/bin/{llama-quantize,llama-cli}
set -euo pipefail

MERGED="${1:?podaj katalog scalonego modelu}"
NAME="${2:?podaj nazwe modelu w ollama}"
QUANT="${3:-q4_k_m}"

LLAMA=/home/user/ai/llama.cpp
BIN="$LLAMA/build/bin"
OUT="/opt/agent-finetune/models/gguf"
mkdir -p "$OUT"

if [ ! -x "$BIN/llama-quantize" ]; then
    echo "BLAD: brak $BIN/llama-quantize - dokończ build llama.cpp" >&2
    exit 1
fi

echo "[1/3] konwersja HF -> GGUF (bf16)..."
/home/user/ai/venv/bin/python "$LLAMA/convert_hf_to_gguf.py" "$MERGED" \
    --outfile "$OUT/${NAME}-bf16.gguf" --outtype bf16

echo "[2/3] kwantyzacja -> $QUANT ..."
"$BIN/llama-quantize" "$OUT/${NAME}-bf16.gguf" \
    "$OUT/${NAME}-${QUANT}.gguf" "$QUANT"

echo "[3/3] import do Ollama..."
/home/user/ai/venv/bin/python /opt/agent-finetune/scripts/make_modelfile.py \
    --out "/tmp/Modelfile.${NAME}" \
    --gguf "$OUT/${NAME}-${QUANT}.gguf"
ollama create "$NAME" -f "/tmp/Modelfile.${NAME}"

echo "GOTOWE. Test:"
echo "  ollama run $NAME"
echo "  ollama run $NAME --verbose"
