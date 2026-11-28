#!/usr/bin/env python3
"""Uruchamia kod Pythona z lekcji i zostawia tylko te, ktore dzialaja.

To jest "nagroda weryfikowalna": do treningu wchodzi wylacznie rozumowanie,
ktore doprowadzilo do kodu przechodzacego testy.

Uzycie:
  python exec_filter.py --in data/train_candidates.jsonl \
      --pass-out data/exec_pass.jsonl --fail-out data/exec_fail.jsonl \
      --skip-out data/exec_skipped.jsonl --timeout 60

Zasady:
  * Bierzemy WSZYSTKIE bloki ```python z odpowiedzi asystenta, w kolejnej
    kolejnosci, laczymy w jeden plik i uruchamiamy `python -I`.
    (Blok rozwiazania definiuje funkcje, blok weryfikacji ma assert-y.)
  * Bloki o innym jezyku niz dokladnie "python" (np. ```python-niedzialajacy
    dla nieudanej pierwszej proby naprawy) sa POMIJANE.
  * Lekcja bez bloku python -> "skipped" (np. JS/Solidity: sprawdz je
    innymi narzedziami - node, forge test).
  * Sukces = kod wyjscia 0 w limicie czasu.

BEZPIECZENSTWO: uruchamiasz kod napisany przez model. Rob to w WSL, w
jednorazowym katalogu, bez kluczy i sekretow w srodowisku. Skrypt czysci
zmienne srodowiskowe (nie widac kluczy API) i ogranicza czas oraz pamiec,
ale NIE blokuje sieci - jesli to wazne, uruchom w kontenerze/VM bez sieci.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

FENCE_RE = re.compile(r"```([a-zA-Z0-9_+\-]*)\n(.*?)```", re.DOTALL)


def python_blocks(text: str):
    return [
        code
        for lang, code in FENCE_RE.findall(text)
        if lang.lower() in ("python", "py")
    ]


def limit_resources(mem_mb: int):
    def _set():
        try:
            import resource

            resource.setrlimit(resource.RLIMIT_AS, (mem_mb * 1024 * 1024,) * 2)
            resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
        except Exception:
            pass

    return _set


def run_code(code: str, timeout: int, mem_mb: int):
    with tempfile.TemporaryDirectory() as d:
        script = Path(d) / "lesson.py"
        script.write_text(code, encoding="utf-8")
        env = {
            "PATH": "/usr/bin:/bin",
            "HOME": d,
            "LANG": "C.UTF-8",
            "PYTHONHASHSEED": "0",
        }
        try:
            r = subprocess.run(
                [sys.executable, "-I", str(script)],
                cwd=d,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout,
                preexec_fn=limit_resources(mem_mb),
            )
        except subprocess.TimeoutExpired:
            return False, f"TIMEOUT>{timeout}s"
        if r.returncode != 0:
            tail = (r.stderr or r.stdout).strip().splitlines()[-3:]
            return False, " | ".join(tail)[:400]
        return True, ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--pass-out", required=True)
    ap.add_argument("--fail-out", required=True)
    ap.add_argument("--skip-out", required=True)
    ap.add_argument("--timeout", type=int, default=60)
    ap.add_argument("--mem-mb", type=int, default=2048)
    args = ap.parse_args()

    n_pass = n_fail = n_skip = 0
    outs = {}
    for k in ("pass", "fail", "skip"):
        path = getattr(args, f"{k}_out")
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        outs[k] = open(path, "w", encoding="utf-8")

    with open(args.inp, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            answer = obj["messages"][-1]["content"]
            blocks = python_blocks(answer)
            if not blocks:
                outs["skip"].write(json.dumps(obj, ensure_ascii=False) + "\n")
                n_skip += 1
                continue
            ok, err = run_code("\n\n".join(blocks), args.timeout, args.mem_mb)
            if ok:
                obj.setdefault("meta", {})["exec"] = "pass"
                outs["pass"].write(json.dumps(obj, ensure_ascii=False) + "\n")
                n_pass += 1
            else:
                obj.setdefault("meta", {})["exec"] = "fail"
                obj["meta"]["exec_error"] = err
                outs["fail"].write(json.dumps(obj, ensure_ascii=False) + "\n")
                n_fail += 1
                print(f"[FAIL] {obj.get('meta', {}).get('topic', '?')}: {err}")

    for o in outs.values():
        o.close()
    print(f"pass: {n_pass}   fail: {n_fail}   skipped (bez bloku python): {n_skip}")


if __name__ == "__main__":
    main()
