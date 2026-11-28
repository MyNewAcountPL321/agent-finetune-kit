#!/usr/bin/env python3
"""Scala adapter LoRA z baza Bielik i zapisuje model 16-bit (safetensors).

To pierwszy krok eksportu do GGUF. Drugi krok robi scripts/gguf_from_merged.sh.

Uzycie:
  python merge_lora.py --adapter runs/sft02/adapter --out models/bielik-krypto-merged16

UWAGA (RAM): scalanie do 16-bit potrzebuje ~22 GB RAM. Jesli rownolegle
chodzi trening, poczekaj az skonczy albo uzyj --device cpu z duzym swapem.
"""

import argparse
import os
from pathlib import Path

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

BASE = "/opt/agent-finetune/models/Bielik-11B-v3.1-Instruct"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--max-seq", type=int, default=4096)
    args = ap.parse_args()

    from unsloth import FastLanguageModel

    # Unsloth wykrywa adapter_config.json i sam dociaga baze (base_model_name_or_path).
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=args.adapter,
        max_seq_length=args.max_seq,
        load_in_4bit=True,
        dtype=None,
    )

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    model.save_pretrained_merged(str(out), tokenizer, save_method="merged_16bit")
    print("OK: scalony model 16-bit ->", out)


if __name__ == "__main__":
    main()
