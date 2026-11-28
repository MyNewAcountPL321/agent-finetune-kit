#!/usr/bin/env bash
# Serwer llama.cpp z NATYWNYM szablonem Bielika (--jinja).
#
# Dlaczego tak, a nie Ollama: --jinja bierze chat_template.jinja PROSTO z modelu,
# wiec narzedzia (<tool_call>), tury <|im_start|>tool z "name=/id=" i rozumowanie
# </think> dzialaja DOKLADNIE tak, jak model byl uczony. Ollama wymaga recznego
# odtworzenia tego w Go-templacie, co latwo rozjechac z treningiem.
#
# Uzycie:
#   ./scripts/serve_llamacpp.sh /opt/agent-finetune/models/gguf/bielik-krypto-q4_k_m.gguf
#   ./scripts/serve_llamacpp.sh <gguf> 8080 32768
#
# Potem w Cline (konsola):
#   provider: "OpenAI Compatible"
#   base URL: http://127.0.0.1:8080/v1
#   model:    bielik-krypto
#
# Test tool-callingu bez Cline:
#   curl -s http://127.0.0.1:8080/v1/chat/completions -H 'Content-Type: application/json' -d '{
#     "model":"bielik-krypto","messages":[{"role":"user","content":"ile plikow w katalogu?"}],
#     "tools":[{"type":"function","function":{"name":"run_commands",
#       "description":"Runs shell commands","parameters":{"type":"object",
#       "properties":{"commands":{"type":"array","items":{"type":"string"}}},"required":["commands"]}}}]
#   }' | head -c 600
set -euo pipefail

GGUF="${1:?podaj sciezke do pliku .gguf}"
PORT="${2:-8080}"
CTX="${3:-32768}"
LLAMA="${LLAMA_DIR:-/home/user/ai/llama.cpp}"
BIN="$LLAMA/build/bin/llama-server"

if [ ! -x "$BIN" ]; then
    echo "BLAD: brak $BIN - dokończ build llama.cpp (cmake --build build -j 12)" >&2
    exit 1
fi
if [ ! -f "$GGUF" ]; then
    echo "BLAD: brak pliku $GGUF" >&2
    exit 1
fi

echo "=== Bielik agent server ==="
echo " model:  $GGUF"
echo " port:   $PORT   kontekst: $CTX"
echo " szablon: NATYWNY z GGUF (--jinja) -> narzedzia +  thinking dzialaja 1:1 z treningiem"
echo "==========================="

# -ngl 99        : wszystkie warstwy na GPU
# --jinja        : KLUCZ - uzyj chat_template z modelu (obsluga tools/tool_calls)
# --cache-type-k/v q8_0 : KV cache 8-bit (2x wiekszy kontekst niz fp16)
# --flash-attn   : szybsza uwaga
# --no-mmap      : model w RAM/VRAM bez stronicowania (mniej zaciec)
exec "$BIN" \
    -m "$GGUF" \
    --alias bielik-krypto \
    -ngl 99 \
    --jinja \
    --chat-template-file /opt/agent-finetune/models/bielik_tools.jinja \
    --host 127.0.0.1 \
    --port "$PORT" \
    -c "$CTX" \
    --cache-type-k q8_0 \
    --cache-type-v q8_0 \
    --flash-attn on \
    --metrics
