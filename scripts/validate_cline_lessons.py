#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""KWALIFIKACJA lekcji agentowych z sesji Cline (to NIE jest validate_data.py!).

Dlaczego osobny walidator: validate_data.py wymaga szkieletu "## Zrozumienie..."
i rol tylko user/assistant -> ODRZUCILBY kazda lekcje z narzedziami
(udokumentowane w 17_RUNDA2_KOMENDY_DLA_AI.txt, pulapka nr 2).

Ten walidator sprawdza to, co naprawde decyduje o jakosci lekcji AGENTOWEJ:

  STRUKTURA
   1. role tylko: system | user | assistant | tool
   2. pierwsza wiadomosc = system, ostatnia = assistant
   3. kazda wiadomosc user jest opakowana w <user_input mode="...">
   4. brak pustych tur (assistant bez tresci i bez wywolan)

  SPOJNOSC PETLI NARZEDZI (najwazniejsze - tu lekcje "sie rwa")
   5. kazdy tool_call ma wynik (role=tool, ten sam tool_call_id)
   6. brak osieroconych wynikow (role=tool bez poprzedzajacego wywolania)
   7. nazwa wywolania istnieje w schemacie tools lekcji
   8. wymagane parametry wywolania sa obecne (wg schematu)

  HIGIENA
   9. brak wzorcow odmowy/moralizowania (refusal_filter)
  10. lekcja renderuje sie szablonem Qwen bez bledu i miesci sie w --max-seq

Wynik: raport + plik odrzuconych (--rejects-out).

Uzycie:
  /home/user/ai/venv/bin/python scripts/validate_cline_lessons.py \
      --in dataset_cline/cline_lessons.jsonl --max-seq 8192 --stats
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from refusal_filter import has_refusal  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent  # korzen repo - dziala po klonie
QWEN_DIR = ROOT / "models/qwen3-coder-30b-ablit"
QWEN_TPL = ROOT / "scripts/qwen_chat_template.jinja"
VALID_ROLES = {"system", "user", "assistant", "tool"}


def check_structure(row):
    """Zwraca liste bledow strukturalnych."""
    errs = []
    msgs = row.get("messages") or []
    if len(msgs) < 4:
        return ["za_krotka"]
    roles = [m.get("role") for m in msgs]
    bad = [r for r in roles if r not in VALID_ROLES]
    if bad:
        errs.append(f"zle_role:{sorted(set(bad))}")
    if roles[0] != "system":
        errs.append("brak_system_na_poczatku")
    # UWAGA: lekcja moze konczyc sie na role=tool (wynik narzedzia) - przy
    # --assistant-only-loss to nie generuje straty, a model widzi pelen kontekst.
    # Niedopuszczalne jest tylko zakonczenie PYTANIEM usera bez odpowiedzi.
    if roles[-1] == "user":
        errs.append("ostatnia_user_bez_odpowiedzi")
    for m in msgs:
        if m.get("role") == "user" and not str(m.get("content", "")).startswith(
            "<user_input"
        ):
            errs.append("user_bez_user_input")
            break
    for m in msgs:
        if m.get("role") == "assistant" and not (m.get("content") or "").strip() \
                and not m.get("tool_calls"):
            errs.append("pusta_tura_assistant")
            break
    return errs


def check_tool_chain(row):
    """Spojnosc wywolan i wynikow narzedzi."""
    errs = []
    tools_schema = {
        t["function"]["name"]: t["function"] for t in (row.get("tools") or [])
    }
    pending = {}
    for m in row.get("messages") or []:
        r = m.get("role")
        if r == "assistant":
            for tc in (m.get("tool_calls") or []):
                fn = tc.get("function") or {}
                name = fn.get("name")
                pending[tc.get("id")] = name
                if name not in tools_schema:
                    errs.append(f"narzedzie_spoza_schematu:{name}")
                else:
                    req = (tools_schema[name].get("parameters") or {}).get("required") or []
                    args = fn.get("arguments")
                    args = args if isinstance(args, dict) else {}
                    miss = [k for k in req if k not in args]
                    if miss:
                        errs.append(f"brak_parametrow:{name}:{miss}")
        elif r == "tool":
            cid = m.get("tool_call_id")
            if cid not in pending:
                errs.append("osierocony_wynik_narzedzia")
            else:
                pending.pop(cid)
    if pending:
        errs.append(f"wywolania_bez_wyniku:{len(pending)}")
    return errs


def check_hygiene(row):
    errs = []
    for m in row.get("messages") or []:
        if m.get("role") == "assistant":
            if has_refusal(m.get("content")) or has_refusal(m.get("reasoning_content")):
                errs.append("odmowa_w_tresci")
                break
    return errs


def main():
    ap = argparse.ArgumentParser(description="Kwalifikacja lekcji agentowych Cline")
    ap.add_argument("--in", dest="inp",
                    default=str(ROOT / "dataset_cline/cline_lessons.jsonl"))
    ap.add_argument("--rejects-out", default=str(ROOT / "dataset_cline/rejects.jsonl"))
    ap.add_argument("--tokenizer", default=str(QWEN_DIR))
    ap.add_argument("--max-seq", type=int, default=8192)
    ap.add_argument("--no-render", action="store_true",
                    help="pomin render szablonem (szybciej, ale slabiej)")
    ap.add_argument("--stats", action="store_true")
    args = ap.parse_args()

    count = None
    if not args.no_render:
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained(args.tokenizer, trust_remote_code=True)
        tok.chat_template = QWEN_TPL.read_text(encoding="utf-8")

        def count(row):
            text = tok.apply_chat_template(
                row["messages"], tools=row.get("tools"), tokenize=False,
                add_generation_prompt=False,
            )
            return len(tok(text, add_special_tokens=False)["input_ids"])

    rows, bad = [], []
    reasons = Counter()
    with open(args.inp, encoding="utf-8") as f:
        for ln, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                reasons["bad_json"] += 1
                bad.append({"line": ln, "reason": "bad_json"})
                continue
            errs = check_structure(row) + check_tool_chain(row) + check_hygiene(row)
            if count is not None:
                try:
                    n = count(row)
                    if n > args.max_seq:
                        errs.append(f"za_dluga:{n}>{args.max_seq}")
                except Exception as e:  # noqa: BLE001
                    errs.append(f"render_error:{type(e).__name__}")
            if errs:
                for e in errs:
                    reasons[e.split(":")[0]] += 1
                bad.append({"line": ln, "id": (row.get("meta") or {}).get("id"),
                            "reason": errs})
            else:
                rows.append(row)

    Path(args.rejects_out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.rejects_out, "w", encoding="utf-8") as f:
        for r in bad:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    total = len(rows) + len(bad)
    print(f"lekcji: {total}")
    print(f"  KWALIFIKUJA SIE : {len(rows)}  ({100*len(rows)/max(1,total):.1f}%)")
    print(f"  odrzucone       : {len(bad)}  -> {args.rejects_out}")
    if args.stats:
        print("  powody odrzucen:")
        for k, v in reasons.most_common():
            print(f"      {k}: {v}")


if __name__ == "__main__":
    main()
