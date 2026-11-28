#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ewaluacja ADAPTERA LoRA bezposrednio w Pythonie (bez Ollamy/GGUF).

Laduje baze (4-bit) + adapter PEFT i generuje odpowiedzi na prompty z
eval_prompts.txt. Sluzy do szybkiej oceny "czy model lapie styl".

Uzycie:
  python eval_adapter.py \
    --base /opt/agent-finetune/models/Bielik-11B-v3.1-Instruct \
    --adapter /opt/agent-finetune/runs/sft01/adapter \
    --prompts scripts/eval_prompts.txt \
    --out /opt/agent-finetune/runs/eval_sft01.md --limit 6
"""
from unsloth import FastLanguageModel  # noqa: I001 - musi byc przed transformers

import argparse
from pathlib import Path

import torch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="/opt/agent-finetune/models/Bielik-11B-v3.1-Instruct")
    ap.add_argument("--adapter", default="/opt/agent-finetune/runs/sft01/adapter")
    ap.add_argument("--prompts", default="/opt/agent-finetune/scripts/eval_prompts.txt")
    ap.add_argument("--out", default="/opt/agent-finetune/runs/eval_sft01.md")
    ap.add_argument("--limit", type=int, default=0, help="0 = wszystkie prompty")
    ap.add_argument("--max-seq", type=int, default=4096)
    ap.add_argument("--max-new", type=int, default=900)
    ap.add_argument("--temperature", type=float, default=0.2)
    args = ap.parse_args()

    prompts = [
        l.strip()
        for l in Path(args.prompts).read_text(encoding="utf-8").splitlines()
        if l.strip() and not l.startswith("#")
    ]
    if args.limit:
        prompts = prompts[: args.limit]
    print(f"Promptow do oceny: {len(prompts)}")

    tokenizer = None
    print(f"Laduje baze: {args.base}")
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=args.base,
        max_seq_length=args.max_seq,
        load_in_4bit=True,
        dtype=None,
    )

    # dolacz adapter LoRA
    try:
        from peft import PeftModel

        if Path(args.adapter).exists():
            print(f"Dolaczam adapter: {args.adapter}")
            model = PeftModel.from_pretrained(model, args.adapter)
        else:
            print(f"[uwaga] brak adaptera {args.adapter} - oceniam sama baze")
    except Exception as e:  # noqa: BLE001
        print(f"[uwaga] nie udalo sie dolaczyc adaptera: {e}")

    FastLanguageModel.for_inference(model)

    lines = [f"# Eval adaptera: {args.adapter}\n"]
    for i, p in enumerate(prompts, 1):
        print(f"[{i}/{len(prompts)}] {p[:70]}")
        msgs = [{"role": "user", "content": p}]
        text = tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer(text, return_tensors="pt").to("cuda")
        with torch.no_grad():
            out = model.generate(
                **inputs,
                max_new_tokens=args.max_new,
                do_sample=args.temperature > 0,
                temperature=args.temperature,
                top_p=0.9,
                repetition_penalty=1.05,
            )
        gen = out[0][inputs["input_ids"].shape[1]:]
        ans = tokenizer.decode(gen, skip_special_tokens=True)
        lines.append(
            f"\n## {i}. {p}\n\n{ans}\n\n"
            f"**Ocena (wpisz):** styl [ ]  zrozumienie [ ]  kod dziala [ ]  API prawdziwe [ ]\n"
        )

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(lines), encoding="utf-8")
    print("Zapisano:", args.out)


if __name__ == "__main__":
    main()
