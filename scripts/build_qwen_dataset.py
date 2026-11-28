#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Buduje ZJEDNOLICONY dataset do treningu Qwen3-Coder:
   (1) lekcje z prawdziwych rozmow Cline   (dataset_cline/cline_lessons.jsonl)
   (2) te same dane, na ktorych uczylismy Bielika (dataset_wartosciowy/*.jsonl)

Po co osobny builder, a nie trening wprost na plikach:
  * WSPOLNY system prompt Cline + WSPOLNY zestaw narzedzi w KAZDYM wierszu
    (train.py uzywa Dataset.from_list -> pyarrow wymaga jednolitego schematu;
     mieszanie "jest tools" / "nie ma tools" konczy sie bledem - patrz build_round2.py),
  * arguments tool_calls ZAWSZE dict (szablon Qwen robi arguments|items; string
    z round2.jsonl trzeba rozwinac, inaczej pyarrow: "cannot mix struct and non-struct"),
  * drugie przejscie filtra ODMOW na CALYM zbiorze (refusal_filter.py) + audyt,
  * dedup i podzial train/eval.

Uzycie:
  /home/user/ai/venv/bin/python scripts/build_qwen_dataset.py --stats
  /home/user/ai/venv/bin/python scripts/build_qwen_dataset.py \
      --bielik-round2 dataset_wartosciowy/round2_train.jsonl --stats
"""

import argparse
import hashlib
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from refusal_filter import find_refusal, sanitize_lines  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent  # korzen repo - dziala po klonie
TOOLS_JSON = ROOT / "lekcje_claudeopus/narzedzia/cline_tools.json"
SYSTEM_TPL = ROOT / "lekcje_claudeopus/narzedzia/cline_system_prompt.tpl"
QWEN_DIR = ROOT / "models/qwen3-coder-30b-ablit"
QWEN_TPL = ROOT / "scripts/qwen_chat_template.jinja"
DEFAULT_TOOLS = ["read_files", "run_commands", "fetch_web_content", "editor", "ask_question"]


def load_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
    return rows


def system_prompt():
    tpl = Path(SYSTEM_TPL).read_text(encoding="utf-8")
    return tpl.format(platform="linux", date="2026-11-28", cwd="/opt/agent-finetune")


def uniform_tools(schemas, names):
    return [
        {"type": "function", "function": {"name": n, **schemas[n]}}
        for n in names
        if n in schemas
    ]


def normalize_arguments(rows):
    """tool_calls[].function.arguments -> dict o wartosciach-stringach (dla Qwen)."""
    fixed = 0
    for r in rows:
        for m in r["messages"]:
            for tc in (m.get("tool_calls") or []):
                fn = tc.get("function") or {}
                a = fn.get("arguments")
                if isinstance(a, str):
                    try:
                        a = json.loads(a)
                    except json.JSONDecodeError:
                        a = {}
                    fixed += 1
                if isinstance(a, dict):
                    fn["arguments"] = {
                        k: (v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
                        for k, v in a.items()
                    }
                else:
                    fn["arguments"] = {}
    return fixed


def wrap_user(text):
    t = (text or "").strip()
    return t if t.startswith("<user_input") else f'<user_input mode="act">{t}</user_input>'


def ensure_system_and_wrap(row, sys_prompt, wrap):
    """Kazdy wiersz: system Cline na poczatku + user w <user_input mode="act">."""
    msgs = row["messages"]
    if not msgs or msgs[0].get("role") != "system":
        msgs = [{"role": "system", "content": sys_prompt}] + msgs
    for m in msgs:
        if m.get("role") == "user" and wrap:
            m["content"] = wrap_user(m.get("content"))
    row["messages"] = msgs
    return row


def assistant_refusal(row):
    for m in row["messages"]:
        if m.get("role") != "assistant":
            continue
        for piece in (m.get("reasoning_content"), m.get("content")):
            h = find_refusal(piece)
            if h:
                return h
    return None


def sanitize_row(row):
    """Usuwa LINIE z odmowa z tur asystenta. Zwraca liczbe usunietych linii."""
    n = 0
    for m in row["messages"]:
        if m.get("role") != "assistant":
            continue
        for field in ("content", "reasoning_content"):
            if m.get(field):
                cleaned, k = sanitize_lines(m[field])
                m[field] = cleaned
                n += k
                if field == "reasoning_content" and not cleaned:
                    m.pop("reasoning_content", None)
    return n


def truncate_to_budget(row, count, max_tokens):
    """Obcina sesje AGENTOWA do budzetu tokenow (usuwajac ogon), zamiast ja wyrzucac.

    Zwraca (row, True) gdy udalo sie obciac, (None, False) gdy sie nie da
    (np. lekcja jednoturowa - obciecie odpowiedzi zepsuloby kod).
    """
    msgs = row["messages"]
    if count(row) <= max_tokens:
        return row, False
    if sum(1 for m in msgs if m["role"] == "assistant") < 3:
        return None, False
    cut = list(msgs)
    for _ in range(80):
        if len(cut) <= 4:
            return None, False
        cut = cut[:-1]
        while cut and cut[-1]["role"] in ("tool", "user"):
            cut = cut[:-1]
        while cut and cut[-1]["role"] == "assistant" and cut[-1].get("tool_calls"):
            cut = cut[:-1]
        if count({"messages": cut, "tools": row["tools"]}) <= max_tokens:
            row["messages"] = cut
            return row, True
    return None, False


def token_counter(tok_path, tpl_path):
    """Zwraca funkcje licznik_tokens(row) uzywajaca PRAWDZIWEGO tokenizera Qwen."""
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(str(tok_path), trust_remote_code=True)
    tok.chat_template = Path(tpl_path).read_text(encoding="utf-8")

    def count(row):
        try:
            text = tok.apply_chat_template(
                row["messages"], tools=row.get("tools"), tokenize=False,
                add_generation_prompt=False,
            )
        except Exception:  # noqa: BLE001
            return 10**9
        return len(tok(text, add_special_tokens=False)["input_ids"])

    return count


def norm_key(row):
    """Klucz dedup: pierwsze pytanie usera + ROZMIAR + ogon rozmowy.

    UWAGA: nie moze byc sam pierwszy user! Okna z JEDNEJ sesji czesto zaczynaja
    sie tym samym pytaniem (dluga petla narzedzi w jednej turze usera), a roznia
    sie dalsza czescia. Sam pierwszy user skasowalby ~25% danych z sesji Cline.
    """
    msgs = row["messages"]
    q = next((m.get("content", "") for m in msgs if m.get("role") == "user"), "")
    tail = (msgs[-1].get("content") or "")[:300]
    n_calls = sum(len(m.get("tool_calls") or []) for m in msgs)
    key = f"{q}\u0000{len(msgs)}\u0000{n_calls}\u0000{tail}"
    return hashlib.sha1(re.sub(r"\s+", " ", key.lower()).encode()).hexdigest()


def prepare_row(r, sys_prompt, wrap, tools, seen):
    """Wspolna obrobka wiersza (dla wszystkich zrodel). Zwraca (row|None, powod, n_rm)."""
    if "messages" not in r:
        return None, "bad", 0
    r = ensure_system_and_wrap(r, sys_prompt, wrap)
    n_rm = sanitize_row(r)
    if assistant_refusal(r) or not any(
        (m.get("content") or "").strip() or m.get("tool_calls")
        for m in r["messages"] if m["role"] == "assistant"
    ) or r["messages"][-1].get("role") == "user":
        return None, "refusal_or_empty_or_user_end", n_rm
    r["tools"] = tools                      # jednolity schemat (pyarrow!)
    r.pop("meta", None)
    k = norm_key(r)
    if k in seen:
        return None, "duplicate", n_rm
    seen.add(k)
    return r, None, n_rm


def main():
    ap = argparse.ArgumentParser(description="Builder datasetu Qwen (Cline + Bielik)")
    ap.add_argument("--cline", default=str(ROOT / "dataset_cline/cline_lessons.jsonl"))
    ap.add_argument("--bielik", default=str(ROOT / "dataset_wartosciowy/train_split.jsonl"),
                    help="DOKLADNIE to, na czym trenowano Bielika runda 1 "
                    "(train_split.jsonl 10722; eval.jsonl 200 bylo trzymane osobno)")
    ap.add_argument("--bielik-round2", default=str(ROOT / "dataset_wartosciowy/round2_train.jsonl"),
                    help="DOKLADNIE to, na czym trenowano Bielika runda 2 (871 wierszy)")
    ap.add_argument("--out-dir", default=str(ROOT / "dataset_qwen"))
    ap.add_argument("--eval-fraction", type=float, default=0.02)
    ap.add_argument("--uniform-tools", default=",".join(DEFAULT_TOOLS),
                    help="wspolny zestaw narzedzi w kazdym wierszu")
    ap.add_argument("--no-wrap-user", action="store_true")
    ap.add_argument("--polish", default=",".join([
                        str(ROOT / "dataset_wartosciowy/04_polski.jsonl"),
                        str(ROOT / "extra/general_pl.jsonl"),
                        str(ROOT / "dataset_cline/pl_glossary.jsonl"),
                        str(ROOT / "dataset_cline/pl_dict.jsonl"),
                    ]),
                    help="polskie zrodla (Qwen3-Coder jest glownie angielski). "
                    "Puste '' = bez polskiego.")
    ap.add_argument("--polish-fraction", type=float, default=0.20,
                    help="docelowy udzial polskich lekcji w calym zbiorze (0.20 = 20%%)")
    ap.add_argument("--polish-priority", default="pl_dict,pl_glossary",
                    help="pliki (po podciagu nazwy), ktore wchodza PIERWSZE - slowniki")
    ap.add_argument("--polish-priority-share", type=float, default=0.6,
                    help="jaka czesc budzetu polskiego dostaje priorytet (0.6 = 60%%)")
    ap.add_argument("--tokenizer", default=str(QWEN_DIR),
                    help="tokenizer do twardego limitu tokenow ('' = wylacz)")
    ap.add_argument("--max-tokens", type=int, default=8192,
                    help="odrzuc lekcje dluzsze niz tyle tokenow (musi zgadzac sie "
                    "z --max-seq w train.py, inaczej trening padnie)")
    ap.add_argument("--seed", type=int, default=3407)
    ap.add_argument("--stats", action="store_true")
    args = ap.parse_args()
    random.seed(args.seed)
    args.polish = [p.strip() for p in (args.polish or "").split(",") if p.strip()]

    schemas = json.load(open(TOOLS_JSON, encoding="utf-8"))
    tools = uniform_tools(
        schemas, [t.strip() for t in args.uniform_tools.split(",") if t.strip()]
    )
    sys_prompt = system_prompt()
    wrap = not args.no_wrap_user
    count = token_counter(args.tokenizer, QWEN_TPL) if args.tokenizer else None

    sources = [("cline", args.cline), ("bielik", args.bielik)]
    if args.bielik_round2 and args.bielik_round2.lower() not in ("", "none"):
        sources.append(("bielik_round2", args.bielik_round2))

    all_rows, stats, seen = [], {}, set()

    def ingest(tag, rows, cap=None):
        kept = 0
        for r in rows:
            out, why, n_rm = prepare_row(r, sys_prompt, wrap, tools, seen)
            if n_rm:
                stats[f"{tag}:refusal_lines_removed"] = (
                    stats.get(f"{tag}:refusal_lines_removed", 0) + n_rm
                )
            if out is None:
                stats[f"{tag}:{why}"] = stats.get(f"{tag}:{why}", 0) + 1
                continue
            out["_src"] = tag
            all_rows.append(out)
            kept += 1
            if cap and kept >= cap:
                break
        stats[f"{tag}:kept"] = kept
        print(f"[{tag}] wczytano {len(rows)} -> zatrzymano {kept}")

    for tag, path in sources:
        ingest(tag, load_jsonl(path))

    # --- POLSKIE LEKCJE (Qwen3-Coder jest glownie angielski - dokladamy PL) ---
    # PRIORYTET: slowniki/tlumaczenia (pl_dict, pl_glossary) wchodza PIERWSZE,
    # bo to one ucza ODPOWIADAC po polsku. Reszta (general_pl) dopelnia budzet.
    if args.polish and args.polish_fraction > 0:
        f = min(max(args.polish_fraction, 0.0), 0.6)
        cap = int(len(all_rows) * f / max(1e-9, (1 - f)))
        prio_keys = [s.strip() for s in args.polish_priority.split(",") if s.strip()]
        prio, rest = [], []
        for path in args.polish:
            rows = load_jsonl(path)
            (prio if any(k in path for k in prio_keys) else rest).extend(rows)
        random.shuffle(prio)
        random.shuffle(rest)
        n_prio = int(cap * min(max(args.polish_priority_share, 0.0), 1.0))
        print(f"[polski] budzet {cap} (udzial {f:.0%}); priorytet {n_prio} z "
              f"{len(prio)} (slowniki), reszta {cap-n_prio} z {len(rest)}")
        ingest("polski_slownik", prio, cap=n_prio)
        ingest("polski_inne", rest, cap=cap - stats.get("polski_slownik:kept", 0))

    n_fix = normalize_arguments(all_rows)
    print(f"[norm] arguments string->dict: {n_fix}")

    # TWARDY limit tokenow prawdziwym tokenizerem (inaczej train.py padnie)
    if count:
        before = len(all_rows)
        keep_rows, over, cut = [], 0, 0
        for r in all_rows:
            if count(r) <= args.max_tokens:
                keep_rows.append(r)
                continue
            r2, was_cut = truncate_to_budget(r, count, args.max_tokens)
            if r2 is not None:
                keep_rows.append(r2)
                cut += 1
            else:
                over += 1
        all_rows = keep_rows
        stats["over_max_tokens"] = over
        stats["truncated_to_budget"] = cut
        print(f"[tok] >{args.max_tokens} tok: obcieto {cut}, odrzucono {over} "
              f"({before} -> {len(all_rows)})")

    random.shuffle(all_rows)
    n_eval = max(1, int(len(all_rows) * args.eval_fraction)) if all_rows else 0
    ev, tr = all_rows[:n_eval], all_rows[n_eval:]
    src_mix = {}
    for r in all_rows:
        s = r.get("_src", "?")
        src_mix[s] = src_mix.get(s, 0) + 1
        r.pop("_src", None)

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("qwen_train.jsonl", tr), ("qwen_eval.jsonl", ev)):
        with open(out / name, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    total = len(all_rows) or 1
    print(f"\ntrain: {len(tr)}  -> {out/'qwen_train.jsonl'}")
    print(f"eval : {len(ev)}  -> {out/'qwen_eval.jsonl'}")
    print("sklad zbioru:")
    for k, v in sorted(src_mix.items(), key=lambda kv: -kv[1]):
        print(f"    {k:14} {v:6}  ({100*v/total:.1f}%)")
    if args.stats:
        print("statystyki:")
        for k, v in sorted(stats.items()):
            print(f"    {k}: {v}")


if __name__ == "__main__":
    main()
