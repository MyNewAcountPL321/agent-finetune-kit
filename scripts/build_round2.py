#!/usr/bin/env python3
"""Sklada dataset RUNDY 2: lekcje agentowe (native, z narzedziami) + probka starych.

Dlaczego mieszamy: 9-11 lekcji agentowych to za malo, zeby zmienic zachowanie,
ale trening na samych lekcjach agentowych spowodowalby katastrofalne zapominanie
(wiedza krypto z 10 922 lekcji). Dlatego agent x N powtorzen + probka starych.

Format wyjsciowy: {"messages": ..., "tools": ...} - czyli tryb konwersacyjny,
wymagany przez train.py --assistant-only-loss (strata tylko na turach asystenta).

Uzycie:
  python scripts/build_round2.py
  python scripts/build_round2.py --agent-repeats 12 --old-fraction 0.5 --seed 3407
"""

import argparse
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # korzen repo - dziala po klonie
CLAUDE = ROOT / "lekcje_claudeopus"
OUT = ROOT / "dataset_wartosciowy" / "round2_train.jsonl"

AGENT_FILES = [
    CLAUDE / "opus_agent_02_native.jsonl",
    CLAUDE / "opus_agent_03_native.jsonl",
    CLAUDE / "opus_agent_04_native.jsonl",
    CLAUDE / "opus_agent_05_native.jsonl",
    CLAUDE / "opus_agent_06_native.jsonl",
    CLAUDE / "opus_agent_07_native.jsonl",
    CLAUDE / "opus_agent_08_native.jsonl",
    CLAUDE / "opus_agent_09_native.jsonl",
    CLAUDE / "opus_agent_10_native.jsonl",
    CLAUDE / "opus_agent_11_native.jsonl",
    CLAUDE / "opus_agent_12_native.jsonl",
    CLAUDE / "opus_agent_13_native.jsonl",
    CLAUDE / "opus_agent_14_native.jsonl",
    CLAUDE / "opus_agent_15_native.jsonl",
    CLAUDE / "opus_agent_16_native.jsonl",
    CLAUDE / "opus_agent_17_native.jsonl",
    CLAUDE / "opus_agent_18_native.jsonl",
    CLAUDE / "opus_agent_19_native.jsonl",
    CLAUDE / "opus_multiturn_01_cline.jsonl",
]
OLD = ROOT / "dataset_wartosciowy" / "train.jsonl"

# Narzedzia, ktorych NIE uczymy (usuwane ze schematow w danych treningowych).
# search_codebase: w Cline buduje indeks i zjada RAM - user nie chce, zeby model
# po niego siegal. Model nie widzi go w treningu, wiec wybierze run_commands+grep.
DROP_TOOLS = {"search_codebase"}


def strip_tools(rows):
    """Usuwa DROP_TOOLS ze schematow i wywala lekcje, ktore ich uzywaja.

    Dodatkowo czysci WZMianki w prompcie systemowym (Cline wymienia
    search_codebase w przykladzie rownoleglych wywolan) - zeby slowo nie
    pojawialo sie w danych ani raz.
    """
    out, dropped = [], 0
    for r in rows:
        tools = r.get("tools")
        if tools:
            used = {tc["function"]["name"]
                    for m in r["messages"] for tc in (m.get("tool_calls") or [])}
            if used & DROP_TOOLS:
                dropped += 1
                continue
            r["tools"] = [t for t in tools if t["function"]["name"] not in DROP_TOOLS]
        for m in r["messages"]:
            c = m.get("content")
            if isinstance(c, str) and any(d in c for d in DROP_TOOLS):
                c = c.replace("read_files, search_codebase, and run_commands",
                              "read_files and run_commands")
                for d in DROP_TOOLS:
                    c = c.replace(d, "run_commands")
                m["content"] = c
        out.append(r)
    return out, dropped


def load(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main():
    global AGENT_FILES, OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent-repeats", type=int, default=12)
    ap.add_argument("--old-fraction", type=float, default=0.5,
                    help="ile starych lekcji wzgledem agentowych (0.5 = polowa)")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--seed", type=int, default=3407)
    ap.add_argument("--from-plan", action="store_true",
                    help="uzyj lekcje_claudeopus/plan/*_plan.jsonl (thinking jako 'Plan:')")
    args = ap.parse_args()

    if args.from_plan:
        AGENT_FILES = [CLAUDE / "plan" / p.name.replace("_native.jsonl", "_plan.jsonl")
                       for p in AGENT_FILES]
        OUT = ROOT / "dataset_wartosciowy" / "round2_plan.jsonl"
        if args.out == str(ROOT / "dataset_wartosciowy" / "round2_train.jsonl"):
            args.out = str(OUT)

    random.seed(args.seed)

    agent = []
    for p in AGENT_FILES:
        if not p.exists():
            print(f"[!] brak {p.name} - pomijam")
            continue
        rows, dropped = strip_tools(load(p))
        agent.extend(rows)
        extra = f" (odrzucone: {dropped} - uzywaly {sorted(DROP_TOOLS)})" if dropped else ""
        print(f"[ok] {p.name}: {len(rows)} lekcji{extra}")

    if not agent:
        raise SystemExit("brak lekcji agentowych")

    # UJEDNOLICENIE SCHEMATU (inaczej pyarrow: "cannot mix struct and non-struct"):
    # kazdy wiersz musi miec ten sam typ pola "tools". Stare lekcje dostaja ten sam
    # zestaw narzedzi - i tak sa one w Cline ZAWSZE dostepne, wiec to realistyczne.
    TOOLS = agent[0]["tools"]
    for r in agent:
        r.setdefault("tools", TOOLS)

    # NORMALIZACJA tool_calls[].function.arguments -> ZAWSZE JSON-string.
    # Lekcje Opusa maja tam dict, moje string -> pyarrow: "cannot mix struct
    # and non-struct". String jest tez formatem OpenAI i tym, co renderuje szablon.
    n_fix = 0
    for r in agent:
        for m in r["messages"]:
            for tc in (m.get("tool_calls") or []):
                fn = tc.get("function") or {}
                if isinstance(fn.get("arguments"), dict):
                    fn["arguments"] = json.dumps(fn["arguments"], ensure_ascii=False)
                    n_fix += 1
    print(f"[norm] arguments dict->str: {n_fix}")

    # powtorzenia: kazda lekcja agentowa tyle samo razy (bez duplikatow w obrebie
    # jednej kopii - shuffle rozklada je po datasecie)
    repeated = agent * args.agent_repeats
    random.shuffle(repeated)

    old_n = int(len(repeated) * args.old_fraction)
    old_pool = load(OLD)
    random.shuffle(old_pool)
    old = [r for r in old_pool if "messages" in r][:old_n]

    data = repeated + old
    for r in data:
        r["tools"] = TOOLS          # jednolity schemat dla pyarrow
    random.shuffle(data)

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for r in data:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print()
    print(f"agentowych unikalnych : {len(agent)}")
    print(f"  x {args.agent_repeats} powtorzen  : {len(repeated)}")
    print(f"starych (probka)      : {len(old)}")
    print(f"RAZEM                 : {len(data)}  -> {args.out}")
    print()
    print("Uruchom (po zakonczeniu biezacego treningu):")
    print("  python scripts/train.py \\")
    print(f"    --train {args.out} \\")
    print("    --base runs/sft_final/adapter --continue-from runs/sft_final/adapter \\")
    print("    --out runs/sft_agent --max-seq 16384 --assistant-only-loss \\")
    print("    --epochs 2 --lr 1e-4 --batch 1 --grad-accum 16 --no-packing")


if __name__ == "__main__":
    main()
