#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_lessons_from_datasets.py -- zwija GOTOWE datasety HF (instrukcje / CoT / SFT)
w lekcje w formacie projektu. BEZ nauczyciela = za darmo.

Podzial:
  * lekcje ze szkieletem  -> teacher_out/  (walidowane validate_data.py)
  * ogolne / PL / matma   -> extra/        (do --mix-extra, bez szkieletu)
Surowy KOD (DISL / yulcode / open-web-math) NIE tu - to material do CPT
(make_cpt_corpus.py / tryb "text" w train.py).

Uzycie (WSL):
  python scripts/make_lessons_from_datasets.py --raw raw/hf \
      --out-lessons teacher_out --out-extra extra \
      --cap-braindao 20000 --cap-samscrack 0 --cap-alpaca 15000 --cap-math 10000
  (cap 0 = wszystko)
"""
import argparse
import glob
import json
import os
import random
from itertools import islice
from pathlib import Path

from datasets import load_dataset


def skeleton(z, p, r, w, pu):
    return ("## Zrozumienie\n%s\n\n## Plan\n%s\n\n## Rozwiazanie\n%s\n\n"
            "## Weryfikacja\n%s\n\n## Pulapki\n%s" % (z, p, r, w, pu))


def rec(user, asst, **meta):
    return {"messages": [{"role": "user", "content": user},
                         {"role": "assistant", "content": asst}], "meta": meta}


def stream(files, cap, seed=42, shuffle_buffer=5000, loader="parquet"):
    """Strumien wierszy z parquet/json (bez ladowania calosci do RAM)."""
    ds = load_dataset(loader, data_files=files, split="train", streaming=True)
    ds = ds.shuffle(seed=seed, buffer_size=shuffle_buffer)
    return ds if not cap else islice(ds, cap)


# ---------------- mappery per dataset ----------------
def map_samscrack(row):
    """Audyty Solidity z chain-of-thought (Claude Opus) -> lekcja audytowa."""
    code = (row.get("contract_code") or "").strip()
    instr = (row.get("input_instruction") or "").strip()
    steps = row.get("reasoning_steps") or []
    steps = "\n".join(steps) if isinstance(steps, list) else str(steps)
    f = row.get("finding") or {}
    sev = f.get("severity", "?")
    cat = f.get("category") or ""
    if cat.strip().lower() in ("", "none", "n/a", "null"):
        cat = "ogolne bezpieczenstwo"
    title = f.get("title", "?")
    if not code or not steps:
        return None
    user = ("przeaudytuj mi ten kontrakt, najbardziej zalezy mi na %s. %s\n\n```solidity\n%s\n```"
            % (cat, instr, code[:12000]))
    asst = skeleton(
        "Audyt kontraktu Solidity. Cel: znalezc realne podatnosci (szczegolnie %s). "
        "Zakladam: %s" % (cat, instr[:200]),
        "1. Przeczytaj kontrakt od poczatku do konca.\n"
        "2. Sprawdz typowe wzorce podatnosci (kontrola dostepu, reentrancy, inicjalizacja).\n"
        "3. Océn waga i skutki.\n4. Zaproponuj poprawke i test.",
        "### Znalezisko [%s] %s (%s)\n\n%s" % (sev, title, cat, steps[:8000]),
        "Test, ktory pada na podatnej wersji i przechodzi na poprawionej (Foundry).",
        "- Nie ufaj danym z zewnatrz ani rolom uprzywilejowanym.\n"
        "- Sprawdz inicjalizacje proxy i kontrole dostepu.",
    )
    return rec(user, asst, task_type="audit", source="samscrack/solidity-audit-cot",
               lang="en", difficulty=3)


def map_braindao(row):
    """Zadanie -> kod Solidity (SFT). Wkladamy w szkielet jako lekcja 'build'."""
    inp = (row.get("input") or "").strip()
    out = (row.get("output") or "").strip()
    if len(inp) < 20 or len(out) < 40:
        return None
    # NIE UCINAJ kodu! Ucieta lekcja = zepsuty Solidity (found <eof>).
    # Za dlugie po prostu pomijamy - lepiej mniej a poprawnych.
    if len(out) > 13000:
        return None
    user = "napisz mi kod solidity do tego zadania: %s" % inp[:1500]
    asst = skeleton(
        "Zadanie: %s" % inp[:400],
        "1. Ustal kontrakty i interfejsy.\n2. Zaimplementuj.\n3. Dodaj zabezpieczenia.\n4. Test.",
        "```solidity\n%s\n```" % out,
        "Skompiluj (solc w wersji z naglowka pragma) i uruchom testy (Foundry/Hardhat).",
        "- Sprawdz wersje pragma i zgodnosc importow (OpenZeppelin).\n"
        "- Uwaga na kontrole dostepu i przeplywy tokenow.",
    )
    return rec(user, asst, task_type="build_module",
               source="braindao/solidity-base-sft-300k-v1", lang="en", difficulty=2)


def map_alpaca_pl(row):
    """Ogolne instrukcje PL (trzymaja jezyk). Bez szkieletu -> extra."""
    instr = (row.get("instruction") or "").strip()
    inp = (row.get("input") or "").strip()
    out = (row.get("output") or "").strip()
    if not instr or not out:
        return None
    user = instr + (("\n\n" + inp) if inp else "")
    return rec(user, out, task_type="general", source="s3nh/alpaca-dolly-pl", lang="pl")


def map_math(row):
    """MathInstruct (CoT) -> extra (matma pod krypto)."""
    instr = (row.get("instruction") or "").strip()
    out = (row.get("output") or "").strip()
    if not instr or not out:
        return None
    return rec(instr, out, task_type="general",
               source="TIGER-Lab/MathInstruct", lang="en")


def run(name, files, mapper, cap, out_path, seen, loader="parquet"):
    if not files:
        print("[%s] brak plikow - pomijam" % name)
        return 0
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(out_path, "w", encoding="utf-8") as f:
        for row in stream(files, cap, loader=loader):
            try:
                obj = mapper(dict(row))
            except Exception:  # noqa: BLE001
                continue
            if not obj:
                continue
            u = obj["messages"][0]["content"][:400]
            if u in seen:
                continue
            seen.add(u)
            obj.setdefault("meta", {})["file"] = os.path.basename(out_path)
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")
            n += 1
    print("[%s] lekcji: %d -> %s" % (name, n, out_path))
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="raw/hf")
    ap.add_argument("--out-lessons", default="teacher_out")
    ap.add_argument("--out-extra", default="extra")
    ap.add_argument("--cap-braindao", type=int, default=20000)
    ap.add_argument("--cap-samscrack", type=int, default=0)
    ap.add_argument("--cap-alpaca", type=int, default=15000)
    ap.add_argument("--cap-math", type=int, default=10000)
    args = ap.parse_args()
    random.seed(42)
    R = args.raw
    g = lambda p: sorted(glob.glob(os.path.join(R, p)))
    seen = set()
    tot = 0
    tot += run("samscrack", g("samscrack__solidity-audit-cot/*.jsonl"),
               map_samscrack, args.cap_samscrack,
               os.path.join(args.out_lessons, "007_ds_audit_cot.jsonl"), seen, loader="json")
    tot += run("braindao", g("braindao__solidity-base-sft-300k-v1/data/*.parquet"),
               map_braindao, args.cap_braindao,
               os.path.join(args.out_lessons, "008_ds_solidity.jsonl"), seen)
    tot += run("alpaca_pl", g("s3nh__alpaca-dolly-instruction-only-polish/data/*.parquet"),
               map_alpaca_pl, args.cap_alpaca,
               os.path.join(args.out_extra, "general_pl.jsonl"), seen)
    tot += run("mathinstruct", g("TIGER-Lab__MathInstruct/MathInstruct.json"),
               map_math, args.cap_math,
               os.path.join(args.out_extra, "math.jsonl"), seen, loader="json")
    print("\nRAZEM lekcji z datasetow: %d" % tot)


if __name__ == "__main__":
    main()
