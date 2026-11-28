#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""exec_filter_multi.py -- WALIDACJA WYKONANIEM dla Python + JS + Solidity.

Po co: AI pisze lekcje, ktore WYGLADAJA dobrze, ale kod bywa zepsuty/wymyslony.
Ten filtr sprawdza REALNIE:
  * python   -> uruchamia kod (python -I) i sprawdza exit 0
  * js/ts    -> node --check (skladnia; TS pomijany - node go nie rozumie)
  * solidity -> `forge fmt` (parser solc; NIE rozwiazuje importow, ale lapie
                bledy skladni - exit 0 = parsowalne, exit 1 = zepsute)

Uzycie:
  python scripts/exec_filter_multi.py --in data/train.jsonl \
      --pass-out data/exec_pass.jsonl --fail-out data/exec_fail.jsonl \
      --skip-out data/exec_skip.jsonl [--timeout 30] [--limit 500]

Wynik: pass = kod sie uruchomil/parsuje; fail = blad; skip = brak kodu
        (np. czysty tekst, audyt bez kodu, TS).
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

FENCE = re.compile(r"```([a-zA-Z0-9_+\-]*)\n(.*?)```", re.DOTALL)
PY_LANGS = {"python", "py"}
JS_LANGS = {"javascript", "js", "node"}
SOL_LANGS = {"solidity", "sol"}

NODE = shutil.which("node")
FORGE = shutil.which("forge")


def blocks(text, langs):
    return [code for lang, code in FENCE.findall(text) if lang.lower() in langs]


def run_py(code, timeout):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "lesson.py"
        p.write_text(code, encoding="utf-8")
        env = {"PATH": "/usr/bin:/bin", "HOME": d, "LANG": "C.UTF-8", "PYTHONHASHSEED": "0"}
        try:
            r = subprocess.run([sys.executable, "-I", str(p)], cwd=d, env=env,
                               capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return False, "TIMEOUT>%ds" % timeout
        if r.returncode != 0:
            tail = (r.stderr or r.stdout).strip().splitlines()[-3:]
            return False, " | ".join(tail)[:300]
        return True, ""


def check_js(code, timeout):
    if not NODE:
        return None, "brak node"
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "lesson.js"
        p.write_text(code, encoding="utf-8")
        try:
            r = subprocess.run([NODE, "--check", str(p)], capture_output=True,
                               text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return False, "TIMEOUT"
        if r.returncode != 0:
            return False, (r.stderr or "").strip().splitlines()[-2:][0][:300] if r.stderr else "blad"
        return True, ""


def check_sol(code, timeout):
    if not FORGE:
        return None, "brak forge"
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "lesson.sol"
        p.write_text(code, encoding="utf-8")
        try:
            r = subprocess.run([FORGE, "fmt", str(p)], capture_output=True,
                               text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return False, "TIMEOUT"
        if r.returncode != 0:
            err = (r.stderr or r.stdout or "").strip()
            lines = [ln for ln in err.splitlines() if "error" in ln.lower()][:2]
            return False, (" | ".join(lines) or err[:250])
        return True, ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--pass-out", required=True)
    ap.add_argument("--fail-out", required=True)
    ap.add_argument("--skip-out", required=True)
    ap.add_argument("--timeout", type=int, default=30)
    ap.add_argument("--limit", type=int, default=0, help="0 = wszystkie")
    args = ap.parse_args()

    print("node:", NODE or "BRAK", "| forge:", FORGE or "BRAK")
    outs = {}
    for k in ("pass", "fail", "skip"):
        p = Path(getattr(args, f"{k}_out"))
        p.parent.mkdir(parents=True, exist_ok=True)
        outs[k] = open(p, "w", encoding="utf-8")
    n = {"pass": 0, "fail": 0, "skip": 0}

    with open(args.inp, encoding="utf-8") as f:
        for i, line in enumerate(f):
            if args.limit and i >= args.limit:
                break
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            ans = obj["messages"][-1]["content"]

            py = blocks(ans, PY_LANGS)
            js = blocks(ans, JS_LANGS)
            sol = blocks(ans, SOL_LANGS)

            ok, err, kind = None, "", "?"
            if py:
                kind = "python"
                ok, err = run_py("\n\n".join(py), args.timeout)
            elif sol:
                kind = "solidity"
                ok, err = check_sol("\n\n".join(sol), args.timeout)
            elif js:
                kind = "js"
                ok, err = check_js("\n\n".join(js), args.timeout)

            if ok is None and kind == "?":
                outs["skip"].write(json.dumps(obj, ensure_ascii=False) + "\n"); n["skip"] += 1
            elif ok is None:
                obj.setdefault("meta", {})["exec"] = "no_tool"
                outs["skip"].write(json.dumps(obj, ensure_ascii=False) + "\n"); n["skip"] += 1
            elif ok:
                obj.setdefault("meta", {})["exec"] = "pass_" + kind
                outs["pass"].write(json.dumps(obj, ensure_ascii=False) + "\n"); n["pass"] += 1
            else:
                obj.setdefault("meta", {})["exec"] = "fail_" + kind
                obj["meta"]["exec_error"] = err
                outs["fail"].write(json.dumps(obj, ensure_ascii=False) + "\n"); n["fail"] += 1

    for o in outs.values():
        o.close()
    tot = sum(n.values())
    print("RAZEM %d | pass: %d | fail: %d | skip: %d" % (tot, n["pass"], n["fail"], n["skip"]))
    if tot:
        print("skutecznosc: %.1f%% pass, %.1f%% fail, %.1f%% skip"
              % (100.0 * n["pass"] / tot, 100.0 * n["fail"] / tot, 100.0 * n["skip"] / tot))


if __name__ == "__main__":
    main()
