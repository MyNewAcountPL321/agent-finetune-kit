#!/usr/bin/env python3
"""Konwersja lekcji: reasoning_content (thinking) -> tekst "Plan: ..." w content.

Po co: Qwen3-Coder / Qwen2.5-Coder NIE MAJA kanalu  thinking w szablonie,
wiec `reasoning_content` zostalby POMINIETY przy treningu. Zeby nie tracic
rozumowania, przenosimy je do tresci jako jawny prefiks "Plan: ...".

WAZNE: oryginaly zostaja NIETKNIETE. Piszemy do lekcje_claudeopus/plan/.

Uzycie:
  python scripts/thinking_to_plan.py
  python scripts/thinking_to_plan.py --out-dir lekcje_claudeopus/plan
"""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # korzen repo - dziala po klonie
SRC = ROOT / "lekcje_claudeopus"
PATTERN = "opus_agent_*_native.jsonl"
MARK = "Plan: "


def convert_lesson(obj):
    """reasoning_content -> 'Plan: ...' na poczatku content; usuwa pole."""
    n = 0
    for m in obj["messages"]:
        rc = m.get("reasoning_content")
        if not rc:
            m.pop("reasoning_content", None)
            continue
        body = (m.get("content") or "").strip()
        m["content"] = f"{MARK}{rc.strip()}\n\n{body}" if body else f"{MARK}{rc.strip()}"
        del m["reasoning_content"]
        n += 1
    return obj, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(SRC))
    ap.add_argument("--out-dir", default=str(SRC / "plan"))
    ap.add_argument("--pattern", default=PATTERN)
    args = ap.parse_args()

    src, out = Path(args.src), Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    files = sorted(src.glob(args.pattern))
    if not files:
        raise SystemExit(f"brak plikow {args.pattern} w {src}")

    total_lessons = total_turns = 0
    for f in files:
        rows = []
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            obj, n = convert_lesson(json.loads(line))
            total_turns += n
            rows.append(obj)
        total_lessons += len(rows)
        dest = out / f.name.replace("_native.jsonl", "_plan.jsonl")
        dest.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
                        encoding="utf-8")
        print(f"  {f.name:<36} -> {dest.name:<34} ({len(rows)} lekcji)")

    print()
    print(f"Razem: {len(files)} plikow, {total_lessons} lekcji, "
          f"{total_turns} tur z thinking -> Plan:")
    print(f"Wynik: {out}")
    print("Oryginaly z reasoning_content NIE zostaly zmienione.")


if __name__ == "__main__":
    main()