#!/usr/bin/env bash
# Dashboard treningu Qwen3-Coder. Uzycie:
#   ./scripts/watch_qwen.sh                 # jeden odczyt
#   watch -n 30 -c ./scripts/watch_qwen.sh  # odswiezanie co 30 s
#
# Podglad "na zywo" (najprostsze, surowo):
#   tail -F /tmp/qwen_full.log
#
# Podglad CZYSTY (bez paskow postepu, tylko kroki i loss):
#   tail -F /tmp/qwen_full.log | tr '\r' '\n' | grep --line-buffered -E '[0-9]+/2206 \[|loss|Error|Traceback'
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # korzen repo - dziala po klonie
LOG="${1:-/tmp/qwen_full.log}"
OUT="${2:-$ROOT/runs/qwen_sft01}"

if [ ! -f "$LOG" ]; then echo "brak logu: $LOG"; exit 1; fi

LAST=$(tr '\r' '\n' < "$LOG" | grep -E '[0-9]+/[0-9]+ \[' | tail -1)
STEP=$(echo "$LAST" | grep -oE '[0-9]+/[0-9]+' | head -1)
CUR=${STEP%%/*}; TOT=${STEP##*/}
# UWAGA: ostatni pasek jest czesto TUZ PO checkpointcie (co SAVE_STEPS), wiec
# jego s/it jest zawyzone (zapis adaptera + optimizer.pt). Dlatego liczymy
# SREDNIA z calego logu - to ona daje prawdziwa prognoze.
SPEED=$(echo "$LAST" | grep -oE '[0-9.]+s/it' | tail -1)
# Srednia TYLKO z paskow biezacego treningu (total = $TOT). Log moze zawierac
# paski z innych przebiegow (smoke /531, filtrowanie /17634, eval /100) - ich
# s/it zanizyloby srednia nawet 20x.
AVG_SPEED=$(tr '\r' '\n' < "$LOG" \
    | grep -oE "[0-9]+/${TOT} \[[0-9:]+<[0-9:]+, [0-9.]+s/it" \
    | grep -oE '[0-9.]+s/it' | tr -d 's/it' \
    | awk '{s+=$1; n++} END {if (n>0) printf "%.2f", s/n}')
# ETA z sredniego tempa (dokladniejsze niz z ostatniego paska)
ETA_AVG=""
if [ -n "${CUR:-}" ] && [ -n "${TOT:-}" ] && [ -n "${AVG_SPEED:-}" ]; then
    ETA_AVG=$(awk -v c="$CUR" -v t="$TOT" -v s="$AVG_SPEED" \
        'BEGIN {r=(t-c)*s; printf "%dh %02dm", int(r/3600), int((r%3600)/60)}')
fi
ETA=$(echo "$LAST" | grep -oE '<[0-9:]+' | tail -1 | tr -d '<')
DONE=$(echo "$LAST" | grep -oE '\[[0-9:]+<' | head -1 | tr -d '[<')

PCT=0
[ -n "$CUR" ] && [ -n "$TOT" ] && [ "$TOT" != "0" ] && PCT=$(( CUR * 100 / TOT ))

LOSS=$(tr '\r' '\n' < "$LOG" | grep -oE "'loss': '[0-9.]+'" | tail -1 | grep -oE '[0-9.]+')
PHASE="trening"
tr '\r' '\n' < "$LOG" | grep -q 'Tokenizing' && [ -z "$CUR" ] && PHASE="tokenizacja"
tr '\r' '\n' < "$LOG" | grep -q 'Loading weights' && [ -z "$CUR" ] && PHASE="ladowanie wag"

echo "=============================================="
echo " QWEN3-CODER-30B  (agent)     $(date +%H:%M:%S)"
echo "=============================================="
printf " faza:      %s\n" "$PHASE"
printf " krok:      %s / %s   (%s%%)\n" "${CUR:-?}" "${TOT:-?}" "$PCT"
printf " loss:      %s\n" "${LOSS:-?}"
printf " tempo:     %s   (srednia: %s)\n" "${SPEED:-?}" "${AVG_SPEED:-?}s/it"
printf " policzone: %s\n" "${DONE:-?}"
printf " zostalo:   %s   (wg sredniej: %s)\n" "${ETA:-?}" "${ETA_AVG:-?}"
echo "----------------------------------------------"
nvidia-smi --query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw \
    --format=csv,noheader 2>/dev/null \
    | awk -F, '{printf " GPU: util%s | VRAM%s/%s | temp%s | moc%s\n",$1,$2,$3,$4,$5}'
echo "----------------------------------------------"
if [ -d "$OUT/checkpoints" ]; then
    LAST_CKPT=$(ls -1d "$OUT"/checkpoints/checkpoint-* 2>/dev/null | sort -t- -k2 -n | tail -1)
    printf " ostatni checkpoint: %s\n" "${LAST_CKPT:-brak}"
fi
printf " adapter:   %s\n" "$([ -f "$OUT/adapter/adapter_model.safetensors" ] && echo GOTOWY || echo 'w toku')"
echo "=============================================="
echo " wznowienie po awarii:"
echo "   cd \"$ROOT\" && RESUME=1 RANK=16 MAXSEQ=8192 EPOCHS=2 ./scripts/train_qwen.sh"
echo "=============================================="
