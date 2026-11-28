#!/usr/bin/env python3
"""Scala adapter z baza i eksportuje do GGUF (np. Q4_K_M / Q8_0).

Uzycie:
  python export_gguf.py --adapter /opt/agent-finetune/runs/run01/adapter \
      --out /opt/agent-finetune/models/bielik-krypto-run01 \
      --quant q4_k_m --quant q8_0

Unsloth przy pierwszym uzyciu buduje/uzywa llama.cpp - wymaga narzedzi
z pliku 01 (build-essential, cmake). Jesli to sie wywroci, uzyj drogi
recznej z pliku 06 (merge 16-bit + convert_hf_to_gguf.py + llama-quantize).
"""

from unsloth import FastLanguageModel  # noqa: I001

import argparse
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument(
        "--quant",
        action="append",
        default=None,
        help="np. q4_k_m, q5_k_m, q8_0 (mozna podac kilka razy)",
    )
    ap.add_argument("--max-seq", type=int, default=4096)
    ap.add_argument(
        "--merged16",
        action="store_true",
        help="zapisz tez scalony model 16-bit (safetensors) - przyda sie do recznej konwersji",
    )
    args = ap.parse_args()
    quants = args.quant or ["q4_k_m"]

    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=args.adapter,
        max_seq_length=args.max_seq,
        load_in_4bit=True,
    )
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    if args.merged16:
        model.save_pretrained_merged(
            str(out / "merged16"), tokenizer, save_method="merged_16bit"
        )
        print("Zapisano scalony model 16-bit:", out / "merged16")

    for q in quants:
        print(f"Eksport GGUF: {q}")
        model.save_pretrained_gguf(
            str(out / f"gguf_{q}"), tokenizer, quantization_method=q
        )
    print("Gotowe. Pliki .gguf szukaj w:", out)


if __name__ == "__main__":
    main()
