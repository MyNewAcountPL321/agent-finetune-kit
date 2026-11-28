#!/usr/bin/env bash
# Trening QLoRA/LoRA modelu Qwen3-Coder-30B-A3B (abliterated) na danych:
#   dataset_qwen/qwen_train.jsonl  =  rozmowy Cline (wycyszczone z odmow) + dane Bielika
#
# Model to MoE: 30B parametrow razem, ale tylko ~3B aktywnych na token
# (128 ekspertow, 8 na token) -> 4-bit wazy ~16-17 GB i miesci sie na RTX 4090.
#
# Uzycie:
#   ./scripts/train_qwen.sh --smoke          # ~20 krokow, sprawdza VRAM i format
#   ./scripts/train_qwen.sh                  # pelny trening (max-seq 8192)
#   MAXSEQ=4096 ./scripts/train_qwen.sh      # gdy zabraknie VRAM
#   OUT=runs/qwen_sft02 ./scripts/train_qwen.sh
set -euo pipefail

ROOT=/opt/agent-finetune
PY=/home/user/ai/venv/bin/python

BASE="${BASE:-$ROOT/models/qwen3-coder-30b-ablit}"
TRAIN="${TRAIN:-$ROOT/dataset_qwen/qwen_train.jsonl}"
EVAL="${EVAL:-$ROOT/dataset_qwen/qwen_eval.jsonl}"
OUT="${OUT:-$ROOT/runs/qwen_sft01}"
MAXSEQ="${MAXSEQ:-8192}"     # 8192 bezpieczne; 16384 na 24 GB zwykle OOM (MoE + 4-bit)
LR="${LR:-2e-4}"
EPOCHS="${EPOCHS:-2}"
RANK="${RANK:-32}"
GRAD_ACCUM="${GRAD_ACCUM:-16}"
SAVE_STEPS="${SAVE_STEPS:-25}"   # przy dlugim treningu checkpoint co 25 krokow
RESUME_FLAG=""
[ "${RESUME:-0}" = "1" ] && RESUME_FLAG="--resume"
SMOKE=""

for a in "$@"; do
    [ "$a" = "--smoke" ] && SMOKE="--smoke"
done

if [ ! -f "$TRAIN" ]; then
    echo "BLAD: brak $TRAIN - najpierw:" >&2
    echo "  python scripts/cline_sessions_to_lessons.py" >&2
    echo "  python scripts/build_qwen_dataset.py --bielik-round2 dataset_wartosciowy/round2_train.jsonl" >&2
    exit 1
fi

echo "=== TRENING QWEN3-CODER-30B-A3B ==="
echo " baza:        $BASE"
echo " dane:        $TRAIN"
echo " eval:        $EVAL"
echo " out:         $OUT"
echo " max-seq:     $MAXSEQ   lr: $LR   epoki: $EPOCHS   rank: $RANK"
echo " szablon:     scripts/qwen_chat_template.jinja ({% generation %} + reasoning)"
[ -n "$SMOKE" ] && echo " TRYB:        SMOKE (20 krokow)"
echo "==================================="

cd "$ROOT"
exec "$PY" scripts/train.py \
    --train "$TRAIN" \
    --eval  "$EVAL" \
    --base  "$BASE" \
    --chat-template scripts/qwen_chat_template.jinja \
    --out   "$OUT" \
    --max-seq "$MAXSEQ" \
    --assistant-only-loss \
    --no-packing \
    --epochs "$EPOCHS" \
    --lr "$LR" \
    --rank "$RANK" \
    --batch 1 \
    --grad-accum "$GRAD_ACCUM" \
    --save-steps "$SAVE_STEPS" \
    $RESUME_FLAG \
    $SMOKE
