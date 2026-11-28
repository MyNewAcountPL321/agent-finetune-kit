#!/usr/bin/env python3
"""QLoRA fine-tuning Bielika 11B (Unsloth + TRL) na RTX 4090 24 GB.

Uzycie (w WSL, w venv z plikiem 01):
  python train.py --train /opt/agent-finetune/data/train.jsonl \
                  --eval  /opt/agent-finetune/data/eval.jsonl \
                  --out   /opt/agent-finetune/runs/run01

Kolejna runda (doucz dalej poprzedni adapter na nowych danych):
  python train.py ... --out runs/run02 --continue-from runs/run01/adapter --lr 1e-4

Test probny (kilka krokow, sprawdza czy wszystko sie miesci/dziala):
  python train.py ... --smoke
"""

# WAZNE: unsloth musi byc zaimportowany przed trl/transformers.
from unsloth import FastLanguageModel  # noqa: I001

import argparse
import dataclasses
import json
import os
import random
import time
from pathlib import Path

# Mniej fragmentacji alokatora VRAM -> wiekszy max_seq bez OOM (darmowy zysk).
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import torch
from datasets import Dataset
from trl import SFTConfig, SFTTrainer

BASE = "speakleash/Bielik-11B-v3.1-Instruct"
#  v3.1 (na zadanie): MA natywny tool calling w szablonie czatu
#  (tools/tool_choice -> <tool_call>{"name":...,"arguments":...}</tool_call>),
#  dlatego nadaje sie na AGENTA (Cline/Ollama), w odroznieniu od v3.0.
#  Nadpisanie:  --base /opt/agent-finetune/models/Bielik-11B-v3.1-Instruct
#  (lokalna sciezka = szybciej i bez sieci)


def load_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def to_text(tokenizer, rows, max_len, label, fail_on_drop=True):
    """Renderuje lekcje szablonem Bielika.

    - provider_system_prompt=False: nie dokleja zasad Bielika (~4,8k znakow),
      ktorych w Cline nie bedzie (lekcje agentowe maja wlasny prompt Cline).
    - tools=...: definicje narzedzi musza byc w prompcie, inaczej model
      wytrenowany na <tool_call> nie wie, jakie narzedzia istnieja.
    - za dlugie lekcje: GLOSNY blad zamiast cichego odrzucania.
    """
    texts, dropped = [], []
    for r in rows:
        if "text" in r:  # tryb surowego tekstu (etap A: czytanie kodu/dokumentacji)
            text = r["text"] + (tokenizer.eos_token or "")
        else:
            msgs = r["messages"]
            kw = {}
            if r.get("tools"):
                kw["tools"] = r["tools"]
            try:
                text = tokenizer.apply_chat_template(
                    msgs, tokenize=False, add_generation_prompt=False,
                    provider_system_prompt=False, **kw
                )
            except TypeError:
                # starszy transformers: brak provider_system_prompt
                text = tokenizer.apply_chat_template(
                    msgs, tokenize=False, add_generation_prompt=False, **kw
                )
        n_tok = len(tokenizer(text, add_special_tokens=False)["input_ids"])
        if n_tok > max_len:
            dropped.append((n_tok, (r.get("messages") or [{}])[0].get("content", "")[:60]))
            continue
        texts.append({"text": text})
    print(f"[{label}] lekcji: {len(texts)} (za dlugie: {len(dropped)})")
    if dropped:
        print("!" * 70)
        print(f"!!! UWAGA: {len(dropped)} lekcji przekracza --max-seq {max_len}.")
        print("!!! To NIE jest ciche odrzucenie - ponizej najdluzsze:")
        for n_tok, head in sorted(dropped, reverse=True)[:5]:
            print(f"!!!   {n_tok:>6} tok  {head!r}")
        print("!!! Podnies --max-seq albo uzyj --allow-drop, jesli to akceptujesz.")
        print("!" * 70)
        if fail_on_drop:
            raise SystemExit(2)
    return Dataset.from_list(texts)


def to_messages(tokenizer, rows, max_len, label, fail_on_drop=True):
    """Dane KONWERSACYJNE (messages + tools) dla --assistant-only-loss.

    TRL sam nalozy szablon i zamaskuje wszystko poza turami asystenta, wiec model
    NIE uczy sie przewidywac wynikow narzedzi (czyli ich zmyslac). Dlugosc
    sprawdzamy recznie tym samym renderem, zeby limitek byl przewidywalny.
    """
    out, dropped, skipped = [], [], 0
    for r in rows:
        if "messages" not in r:
            skipped += 1
            continue
        kw = {"tools": r["tools"]} if r.get("tools") else {}
        try:
            text = tokenizer.apply_chat_template(
                r["messages"], tokenize=False, add_generation_prompt=False,
                provider_system_prompt=False, **kw
            )
        except TypeError:
            text = tokenizer.apply_chat_template(
                r["messages"], tokenize=False, add_generation_prompt=False, **kw
            )
        n_tok = len(tokenizer(text, add_special_tokens=False)["input_ids"])
        if n_tok > max_len:
            dropped.append((n_tok, str(r["messages"][0].get("content", ""))[:60]))
            continue
        item = {"messages": r["messages"]}
        if r.get("tools"):
            item["tools"] = r["tools"]
        out.append(item)
    print(f"[{label}] lekcji: {len(out)} (za dlugie: {len(dropped)}, bez messages: {skipped})")
    if dropped:
        print("!" * 70)
        print(f"!!! UWAGA: {len(dropped)} lekcji przekracza --max-seq {max_len}:")
        for n_tok, head in sorted(dropped, reverse=True)[:5]:
            print(f"!!!   {n_tok:>6} tok  {head!r}")
        print("!" * 70)
        if fail_on_drop:
            raise SystemExit(2)
    return Dataset.from_list(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--eval", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--base", default=BASE)
    ap.add_argument(
        "--continue-from", default=None, help="sciezka do adaptera z poprzedniej rundy"
    )
    ap.add_argument(
        "--max-seq",
        type=int,
        required=True,
        help="WYMAGANE. Lekcje agentowe po renderze maja ~10k tokenow "
        "(prompt Cline + opisy narzedzi + lekcja) - 16384 to minimum.",
    )
    ap.add_argument(
        "--allow-drop",
        action="store_true",
        help="pozwol na ciche pominiecie lekcji dluzszych niz --max-seq "
        "(domyslnie: glosny blad, zeby nie tracic danych bez wiedzy)",
    )
    ap.add_argument(
        "--assistant-only-loss",
        action="store_true",
        help="licz strate TYLKO na turach asystenta (nie uczy sie przewidywac "
        "wynikow narzedzi ani tur usera). Wymaga danych w formacie messages.",
    )
    ap.add_argument("--epochs", type=float, default=2.0)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--rank", type=int, default=32)
    # batch=1 + grad-accum=16 = ten sam efektywny batch (16), ale polowa szczytu
    # aktywacji -> wiekszy --max-seq bez OOM (efektywny batch = batch * grad-accum).
    ap.add_argument("--batch", type=int, default=1)
    ap.add_argument("--grad-accum", type=int, default=16)
    ap.add_argument(
        "--packing",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="skleja krotkie lekcje w pelne bloki max_seq (wiecej tokenow na krok)",
    )
    ap.add_argument(
        "--optim",
        default="paged_adamw_8bit",
        help="paged_* chroni przed skokami OOM (stany optymalizatora w RAM)",
    )
    ap.add_argument("--eval-samples", type=int, default=100)
    ap.add_argument("--smoke", action="store_true", help="tylko ~20 krokow na probe")
    ap.add_argument("--seed", type=int, default=3407)
    ap.add_argument("--save-steps", type=int, default=200,
                    help="co ile krokow zapisac checkpoint. Przy DLUGIM treningu "
                    "(godziny/dni) ustaw mniejsze (np. 25), zeby po restarcie nie "
                    "tracić calego postepu.")
    ap.add_argument("--resume", action="store_true",
                    help="wznow z ostatniego checkpointu w --out (po restarcie WSL/PC). "
                    "Bez tego dlugi trening przepada przy pierwszej awarii.")
    ap.add_argument(
        "--chat-template",
        default=None,
        help="sciezka do pliku .jinja z szablonem czatu - NADPISUJE szablon z modelu. "
        "Dla Qwen3-Coder podaj scripts/qwen_chat_template.jinja: dodaje {% generation %} "
        "(bez tego --assistant-only-loss nie dziala) i obsluge reasoning_content.",
    )
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    random.seed(args.seed)

    load_from = args.continue_from or args.base
    print(f"Laduje model: {load_from} (4-bit, max_seq={args.max_seq})")
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=load_from,
        max_seq_length=args.max_seq,
        load_in_4bit=True,
        dtype=None,  # auto: bf16 na RTX 4090
    )

    # Nadpisanie szablonu czatu (Qwen3-Coder: {% generation %} + reasoning_content).
    # Robimy to PRZED budowa datasetow, bo to_messages/to_text renderuja juz tym szablonem.
    if args.chat_template:
        tpl_path = Path(args.chat_template)
        if not tpl_path.exists():
            raise SystemExit(f"brak pliku --chat-template: {tpl_path}")
        tokenizer.chat_template = tpl_path.read_text(encoding="utf-8")
        print(f"[cfg] szablon czatu nadpisany z {tpl_path} "
              f"({len(tokenizer.chat_template)} znakow)")

    if not args.continue_from:
        model = FastLanguageModel.get_peft_model(
            model,
            r=args.rank,
            lora_alpha=args.rank,
            lora_dropout=0.0,
            target_modules=[
                "q_proj",
                "k_proj",
                "v_proj",
                "o_proj",
                "gate_proj",
                "up_proj",
                "down_proj",
            ],
            bias="none",
            use_gradient_checkpointing="unsloth",
            random_state=args.seed,
        )

    train_rows = load_jsonl(args.train)
    random.shuffle(train_rows)
    if args.smoke:
        train_rows = train_rows[:64]
    build = to_messages if args.assistant_only_loss else to_text
    train_ds = build(
        tokenizer, train_rows, args.max_seq, "train", fail_on_drop=not args.allow_drop
    )

    eval_ds = None
    if args.eval and Path(args.eval).exists():
        eval_rows = load_jsonl(args.eval)[: args.eval_samples]
        eval_ds = build(
            tokenizer, eval_rows, args.max_seq, "eval", fail_on_drop=not args.allow_drop
        )
        if len(eval_ds) == 0:
            eval_ds = None

    # wypisz przyklad - sprawdz oczami czy format czatu wyglada sensownie
    print("----- PRZYKLAD LEKCJI (pierwsze 600 znakow) -----")
    first = train_ds[0]
    if "text" in first:
        print(first["text"][:600])
    else:  # tryb messages (assistant_only_loss)
        shown = {k: first[k] for k in ("messages",) if k in first}
        print(json.dumps(shown, ensure_ascii=False)[:600])
    print("---------------------------------------------------------------")

    fields = {f.name for f in dataclasses.fields(SFTConfig)}
    cfg = dict(
        output_dir=str(out / "checkpoints"),
        per_device_train_batch_size=args.batch,
        gradient_accumulation_steps=args.grad_accum,
        learning_rate=args.lr,
        lr_scheduler_type="cosine",
        warmup_ratio=0.03,
        weight_decay=0.01,
        optim=args.optim,
        logging_steps=5,
        save_steps=args.save_steps,
        save_total_limit=3,
        seed=args.seed,
        bf16=torch.cuda.is_bf16_supported(),
        fp16=not torch.cuda.is_bf16_supported(),
        report_to="none",
        dataset_text_field="text",
        packing=args.packing,
    )
    # nazwy parametrow roznia sie miedzy wersjami TRL
    cfg["max_length" if "max_length" in fields else "max_seq_length"] = args.max_seq
    if args.assistant_only_loss:
        if "assistant_only_loss" not in fields:
            print("!!! UWAGA: ta wersja TRL nie zna assistant_only_loss - POMIJAM.")
        else:
            cfg["assistant_only_loss"] = True
            if cfg.get("packing"):
                print(
                    "!!! assistant_only_loss + packing: w niektorych wersjach TRL "
                    "to konflikt -> wylaczam packing dla bezpieczenstwa."
                )
                cfg["packing"] = False
            print("[cfg] assistant_only_loss=True (strata tylko na turach asystenta)")
    if "dataset_num_proc" in fields:
        cfg["dataset_num_proc"] = 4
    if args.smoke:
        cfg["max_steps"] = 20
    else:
        cfg["num_train_epochs"] = args.epochs
    if eval_ds is not None:
        cfg["per_device_eval_batch_size"] = 1
        cfg["eval_steps"] = 100
        cfg["eval_strategy" if "eval_strategy" in fields else "evaluation_strategy"] = (
            "steps"
        )

    trainer = SFTTrainer(
        model=model,
        tokenizer=tokenizer,
        train_dataset=train_ds,
        eval_dataset=eval_ds,
        args=SFTConfig(**cfg),
    )

    t0 = time.time()
    trainer.train(resume_from_checkpoint=True if args.resume else None)
    mins = (time.time() - t0) / 60
    print(
        f"Trening zakonczony w {mins:.1f} min. Szczyt VRAM: "
        f"{torch.cuda.max_memory_allocated() / 1e9:.1f} GB"
    )

    adapter_dir = out / "adapter"
    model.save_pretrained(str(adapter_dir))
    tokenizer.save_pretrained(str(adapter_dir))
    (out / "run_config.json").write_text(
        json.dumps(vars(args), indent=2, ensure_ascii=False)
    )
    print(f"Adapter zapisany: {adapter_dir}")


if __name__ == "__main__":
    main()
