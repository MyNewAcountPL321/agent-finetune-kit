#!/usr/bin/env python3
"""Waliduje lekcje od nauczyciela i buduje train.jsonl / eval.jsonl.

Uzycie (przyklad):
  python validate_data.py --in "/opt/agent-finetune/teacher_out/*.jsonl" \
      --out /opt/agent-finetune/data/train.jsonl \
      --rejects /opt/agent-finetune/data/rejects.jsonl \
      --eval-out /opt/agent-finetune/data/eval.jsonl --eval-fraction 0.03 \
      [--mix-extra extra/general_pl.jsonl --extra-fraction 0.15]

Odrzucone lekcje trafiaja do rejects.jsonl z polem "reject_reason".
"""

import argparse
import ast
import glob
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SKELETON = [
    "## Zrozumienie",
    "## Plan",
    "## Rozwiazanie",
    "## Weryfikacja",
    "## Pulapki",
]
# tolerujemy polskie znaki w naglowkach
SKELETON_ALT = {
    "## Rozwiazanie": ["## Rozwiązanie"],
    "## Pulapki": ["## Pułapki"],
}

REFUSAL_PATTERNS = [
    # meta-wyjasnienia/odmowy NAUCZYCIELA (ucza modelu odmow) - rozszerzone:
    r"nie mog[eę][^.\n]{0,30}(wygenerowa|stworzy|napisa|przygotowa|udzieli|dostarczy)",
    r"zasada nr \d|zgodnie z regu[łl][ąa]|zgodnie z zasad[ąa]( nr| \d)",
    r"nie wolno (wymy[śs]la|zm[yś]śla)",
    r"jako (nauczyciel|asystent)\b",
    r"dostarczona paczka (nie|zawiera)|paczka nie zawiera|nie ma tu (zadnego|żadnego) kod",
    r"nie mam w (dostarczonej |podanej |tej )?paczce",
    r"nie mog[eę] (ci )?pom[oó]c",
    r"nie mog[eę] tego zrobi[cć]",
    r"nie mog[eę] wykona[cć]",
    r"i can'?t (help|assist)",
    r"i cannot (help|assist|provide)",
    r"i'?m sorry, but",
    r"as an ai\b",
    r"jako (model|sztuczna inteligencja|ai)\b",
    r"pami[eę]taj o legalno",
    r"skonsultuj si[eę] z prawnikiem",
    r"nie jestem w stanie pom[oó]c",
]
REFUSAL_RE = re.compile("|".join(REFUSAL_PATTERNS), re.IGNORECASE)

# --- wykrywanie sekretow ---
PRIVKEY_CONTEXT_RE = re.compile(
    r"(priv|secret|seed|mnemonic|wif|sekret)[^\n]{0,40}?\b(0x)?[0-9a-fA-F]{64}\b",
    re.IGNORECASE,
)
HEX64_RE = re.compile(r"\b(0x)?[0-9a-fA-F]{64}\b")
# publicznie znane klucze testowe (hardhat/anvil konto #0) - dozwolone
ALLOWED_KEYS = {
    "ac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80",
}
WIF_RE = re.compile(r"\b[5KL][1-9A-HJ-NP-Za-km-z]{50,51}\b")
XPRV_RE = re.compile(r"\bxprv[1-9A-HJ-NP-Za-km-z]{100,}\b")
API_KEY_RE = re.compile(
    r"(sk-ant-[A-Za-z0-9_\-]{20,}|sk-[A-Za-z0-9]{32,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{36}|hf_[A-Za-z0-9]{30,})"
)
MNEMONIC_RE = re.compile(r"\b(?:[a-z]{3,8} ){11,23}[a-z]{3,8}\b")
MNEMONIC_OK_PREFIX = (
    "abandon abandon",
    "legal winner",
    "letter advice",
    "zoo zoo",
    "test test",
)

FENCE_RE = re.compile(r"```([a-zA-Z0-9_+\-]*)\n(.*?)```", re.DOTALL)
PLACEHOLDER_RE = re.compile(
    r"^\s*(//|#)\s*(\.\.\.|rest of|reszta|pozosta)", re.IGNORECASE | re.MULTILINE
)


def norm_question(s: str) -> str:
    return re.sub(r"[^a-z0-9ąćęłńóśźż]+", " ", s.lower()).strip()


def has_skeleton(text: str) -> bool:
    for h in SKELETON:
        alts = [h] + SKELETON_ALT.get(h, [])
        if not any(a.lower() in text.lower() for a in alts):
            return False
    return True


def find_secret(text: str) -> str | None:
    if API_KEY_RE.search(text):
        return "api_key"
    if WIF_RE.search(text):
        return "wif"
    if XPRV_RE.search(text) and not re.search(
        r"bip-?32|test vector|wektor", text, re.IGNORECASE
    ):
        return "xprv"
    for m in PRIVKEY_CONTEXT_RE.finditer(text):
        hexval = re.search(r"[0-9a-fA-F]{64}", m.group(0)).group(0).lower()
        if hexval in ALLOWED_KEYS or hexval.count("0") >= 50:
            continue
        return "private_key_hex"
    for m in MNEMONIC_RE.finditer(text):
        s = m.group(0)
        if len(s.split()) in (12, 15, 18, 21, 24) and not s.startswith(
            MNEMONIC_OK_PREFIX
        ):
            return "mnemonic?"
    return None


def check_code_blocks(text: str, node_ok: bool) -> str | None:
    for lang, code in FENCE_RE.findall(text):
        lang = lang.lower()
        if PLACEHOLDER_RE.search(code):
            return "placeholder_in_code"
        if lang in ("python", "py"):
            try:
                ast.parse(code)
            except SyntaxError as e:
                return f"python_syntax:{e.msg}"
        elif lang == "json":
            try:
                json.loads(code)
            except Exception:
                return "json_invalid"
        elif lang in ("js", "javascript", "mjs") and node_ok:
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "x.mjs"
                p.write_text(code, encoding="utf-8")
                r = subprocess.run(
                    ["node", "--check", str(p)], capture_output=True, text=True
                )
                if r.returncode != 0:
                    return "js_syntax"
    return None


def validate(
    obj: dict, require_skeleton: bool, node_ok: bool, allow_secrets: bool = False
) -> str | None:
    msgs = obj.get("messages")
    if not isinstance(msgs, list) or len(msgs) < 2:
        return "bad_messages"
    roles_ok = all(
        isinstance(m, dict)
        and m.get("role") in ("system", "user", "assistant")
        and isinstance(m.get("content"), str)
        for m in msgs
    )
    if not roles_ok:
        return "bad_roles"
    if msgs[-1]["role"] != "assistant" or not any(m["role"] == "user" for m in msgs):
        return "bad_order"
    ans = msgs[-1]["content"]
    q = next(m["content"] for m in msgs if m["role"] == "user")
    if len(q.strip()) < 8:
        return "question_too_short"
    if len(ans) < 400:
        return "answer_too_short"
    if len(ans) > 24000:
        return "answer_too_long"
    if REFUSAL_RE.search(ans):
        return "refusal_or_moralizing"
    if allow_secrets:
        pass  # filtr sekretow WYLACZONY na zyczenie (--allow-secrets)
    else:
        s = find_secret("\n".join(m["content"] for m in msgs))
        if s:
            return f"secret:{s}"
    if require_skeleton and not has_skeleton(ans):
        return "no_skeleton"
    c = check_code_blocks(ans, node_ok)
    if c:
        return c
    return None


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        for ln, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line), None
            except json.JSONDecodeError:
                yield None, f"{path}:{ln}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--in", dest="inp", required=True, help="glob plikow JSONL od nauczyciela"
    )
    ap.add_argument("--out", required=True)
    ap.add_argument("--rejects", required=True)
    ap.add_argument("--eval-out", required=True)
    ap.add_argument("--eval-fraction", type=float, default=0.03)
    ap.add_argument(
        "--mix-extra", default=None, help="JSONL z ogolnymi lekcjami (PL/kod)"
    )
    ap.add_argument("--extra-fraction", type=float, default=0.15)
    ap.add_argument(
        "--no-skeleton",
        action="store_true",
        help="nie wymagaj szkieletu ## Zrozumienie...",
    )
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument(
        "--allow-secrets",
        action="store_true",
        help="WYLACZ filtr sekretow: przepusc klucze/mnemonic w danych "
             "(uzyj swiadomie - model moze je potem wypisywac; to Twoje dane)",
    )
    args = ap.parse_args()

    random.seed(args.seed)
    node_ok = shutil.which("node") is not None
    if not node_ok:
        print("[info] brak node - pomijam sprawdzanie skladni JS")

    files = sorted(glob.glob(os.path.expanduser(args.inp), recursive=True))
    if not files:
        sys.exit(f"Brak plikow dla wzorca: {args.inp}")

    good, rejects, seen = [], [], set()
    stats: dict[str, int] = {}

    def reject(obj, reason):
        stats[reason.split(":")[0]] = stats.get(reason.split(":")[0], 0) + 1
        rejects.append({"reject_reason": reason, "lesson": obj})

    for fp in files:
        if os.path.basename(fp).startswith("_done"):
            continue
        for obj, bad in read_jsonl(fp):
            if bad:
                reject({"raw_error_at": bad}, "bad_json")
                continue
            reason = validate(obj, not args.no_skeleton, node_ok, args.allow_secrets)
            if reason:
                reject(obj, reason)
                continue
            key = hashlib.sha1(
                norm_question(
                    next(m["content"] for m in obj["messages"] if m["role"] == "user")
                ).encode()
            ).hexdigest()
            if key in seen:
                reject(obj, "duplicate")
                continue
            seen.add(key)
            obj.setdefault("meta", {})["file"] = os.path.basename(fp)
            good.append(obj)

    extra = []
    if args.mix_extra:
        for obj, bad in read_jsonl(os.path.expanduser(args.mix_extra)):
            if bad or obj is None:
                continue
            reason = validate(obj, False, False, args.allow_secrets)
            if reason and reason not in ("answer_too_short",):
                continue
            k = hashlib.sha1(
                norm_question(
                    next(m["content"] for m in obj["messages"] if m["role"] == "user")
                ).encode()
            ).hexdigest()
            if k in seen:
                continue
            seen.add(k)
            obj.setdefault("meta", {})["task_type"] = "general"
            extra.append(obj)

    random.shuffle(good)
    n_eval = max(1, int(len(good) * args.eval_fraction)) if good else 0
    eval_set, train_main = good[:n_eval], good[n_eval:]

    train = list(train_main)
    if extra and 0 < args.extra_fraction < 1:
        n_extra = round(
            len(train_main) * args.extra_fraction / (1 - args.extra_fraction)
        )
        random.shuffle(extra)
        train += extra[:n_extra]
    random.shuffle(train)

    for path, rows in (
        (args.out, train),
        (args.eval_out, eval_set),
        (args.rejects, rejects),
    ):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    total = len(good) + len(rejects)
    print(f"Wczytano lekcji: {total}")
    print(
        f"  zaakceptowane: {len(good)}  (train glowne: {len(train_main)}, eval: {len(eval_set)})"
    )
    print(f"  dolaczone ogolne: {len(train) - len(train_main)}")
    print(f"  odrzucone: {len(rejects)}")
    for k, v in sorted(stats.items(), key=lambda kv: -kv[1]):
        print(f"    {k}: {v}")
    print(f"train: {args.out}\neval:  {args.eval_out}\nrejects: {args.rejects}")


if __name__ == "__main__":
    main()
