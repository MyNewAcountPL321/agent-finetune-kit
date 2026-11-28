#!/usr/bin/env bash
# Trening QLoRA/LoRA modelu Qwen3-Coder-30B-A3B (abliterated) na danych:
#   dataset_qwen/qwen_train.jsonl  =  rozmowy Cline (wycyszczone z odmow) + dane Bielika
#
# Model to MoE: 30B parametrow razem, ale tylko ~3B aktywnych na token
# (128 ekspertow, 8 na token) -> 4-bit wazy ~16-17 GB i miesci sie na RTX 4090.
#
# Uzycie:
#   ./scripts/train_qwen.sh --smoke          # ~20 krokow, sprawdza VRAM i format
#   ./scripts/train_qwen.sh                  # pelny trening (domyslnie rank 8, max-seq 8192)
#   RANK=16 MAXSEQ=4096 ./scripts/train_qwen.sh   # mniejszy max-seq, wiekszy rank
#   OUT=runs/qwen_sft02 ./scripts/train_qwen.sh
set -euo pipefail

ROOT=/opt/agent-finetune
PY=/home/user/ai/venv/bin/python

BASE="${BASE:-$ROOT/models/qwen3-coder-30b-ablit}"
TRAIN="${TRAIN:-$ROOT/dataset_qwen/qwen_train.jsonl}"
EVAL="${EVAL:-$ROOT/dataset_qwen/qwen_eval.jsonl}"
OUT="${OUT:-$ROOT/runs/qwen_sft01}"

# ---------------------------------------------------------------------------
#  VRAM: ZMIERZONE na RTX 4090 24 GB (30B MoE + 4-bit). Patrz
#  docs/19_QWEN_AGENT_TRAINING.md sekcja 10.7.
#
#    rank 32 + max-seq 8192  ->  24 057 / 24 564 MiB (98%) -> DUSI SIE
#    rank 16 + max-seq 8192  ->  tez deadlock (98% VRAM)
#    rank  8 + max-seq 8192  ->  DZIALA (pelne obciazenie GPU, ~26 s/krok)
#
#  Jak rozpoznac, ze trening sie dusi na VRAM (a nie kompiluje kerneli):
#    nvidia-smi pokazuje 100% util, ale MOC ~87 W (4090 powinien 250-400 W),
#    a w dmesg leci:
#        misc dxg: dxgk: dxgkio_make_resident: Ioctl failed: -12
#    (-12 = ENOMEM). Krok NIGDY sie nie skonczy.
#
#  Podnies SWIADOMIE, gdy masz wiecej VRAM niz 24 GB:
#    RANK=32 MAXSEQ=8192 ./scripts/train_qwen.sh
# ---------------------------------------------------------------------------
MAXSEQ="${MAXSEQ:-8192}"
LR="${LR:-2e-4}"
EPOCHS="${EPOCHS:-2}"
RANK="${RANK:-8}"
GRAD_ACCUM="${GRAD_ACCUM:-16}"
SAVE_STEPS="${SAVE_STEPS:-25}"   # przy dlugim treningu checkpoint co 25 krokow
RESUME_FLAG=""
[ "${RESUME:-0}" = "1" ] && RESUME_FLAG="--resume"
SMOKE=""

for a in "$@"; do
    [ "$a" = "--smoke" ] && SMOKE="--smoke"
done

# Ostrzezenie: powyzej zmierzonych wartosci bezpiecznych dla 24 GB.
if [ -n "$SMOKE" ] && { [ "$MAXSEQ" -gt 8192 ] || [ "$RANK" -gt 8 ]; }; then
    echo "UWAGA: smoke z MAXSEQ=$MAXSEQ RANK=$RANK - na 24 GB to moze OOM."
    echo "       Zmierzone bezpieczne: RANK=8 MAXSEQ=8192 (docs/19, sekcja 10.7)."
    echo "       Jesli krok sie nie konczy, sprawdz: dmesg | tail -5  (szukaj -12)"
fi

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
