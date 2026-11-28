#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Konwerter archiwum rozmow CLINE -> lekcje treningowe (JSONL).

Zrodlo:  ~/.cline/data/sessions/<id>/<id>.messages.json
         (kazda sesja: {system_prompt, messages:[{role, content:[bloki]}]};
          bloki: text | thinking | tool_use | tool_result)

Cel:     zamienic PRAWDZIWE sesje agenta (z narzedziami) na rekordy
             {"messages": [...], "tools": [...], "meta": {...}}
         w formacie, ktory przyjmuje scripts/train.py --assistant-only-loss
         (role system/user/assistant/tool, tool_calls, reasoning_content).

KLUCZOWE: z rozmow WYCINAMY WSZYSTKIE ODMOWY (refusal_filter.py). Domyslny tryb
(sanitize) usuwa TYLKO linie z wzorcem odmowy i zostawia reszte sesji; jesli tura
to czysta odmowa bez wywolan narzedzi - obcina sesje w tym miejscu. Kazde trafienie
trafia do --refusals-out (audyt).

Uzycie (podglad na 5 sesjach):
  /home/user/ai/venv/bin/python scripts/cline_sessions_to_lessons.py \
      --limit 5 --stats

Pelny przebieg:
  /home/user/ai/venv/bin/python scripts/cline_sessions_to_lessons.py \
      --out dataset_cline/cline_lessons.jsonl \
      --refusals-out dataset_cline/refusals.jsonl

Wazne flagi:
  --refusal-mode sanitize|truncate|drop|off   (domyslnie sanitize)
  --drop-tools search_codebase,bash           narzedzia preferencyjnie nieuczone
  --drop-tools-policy keep|drop|strip         (domyslnie keep: realne zachowanie)
  --thinking-as think|text|drop               co zrobic z blokiem rozumowania
                                              (domyslnie text -> "Plan: ...", bo Qwen3-Coder
                                               NIE jest modelem myslacym)
  --args-as dict|string                       format tool_calls[].function.arguments
  --max-chars 24000                           dluzsze sesje obcinane do prefiksu (~8k tok)
  --max-tool-chars 4000                       obetnij pojedynczy wynik narzedzia
"""

import argparse
import glob
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from refusal_filter import find_refusal, sanitize_lines  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent  # korzen repo - dziala po klonie
# PRACUJEMY NA KOPII w katalogu projektu (oryginaly w ~/.cline zostaja nietkniete).
# Kopie robi:  cp -r ~/.cline/data/sessions/. /opt/agent-finetune/dataset_cline/sessions_raw/
DEFAULT_SESSIONS = ROOT / "dataset_cline/sessions_raw"
DEFAULT_TOOLS_JSON = ROOT / "lekcje_claudeopus/narzedzia/cline_tools.json"
DEFAULT_SYSTEM_TPL = ROOT / "lekcje_claudeopus/narzedzia/cline_system_prompt.tpl"
ALL_TOOLS = [
    "read_files", "run_commands", "fetch_web_content",
    "editor", "ask_question", "search_codebase",
]

# ---------------------------------------------------------------------------
# ZATWIERDZONE MODELE (decyzja usera, 2026-11-28).
# Zostawiamy TYLKO Claude (Opus/Sonnet) i DeepSeek. Reszta (Nemotron, StepFun,
# Qwen-Coder, GLM, diffusiongemma, llama-3.1-8b) wypada - dawaly slabszy kod.
# Model jest zapisany PER TURA (modelInfo), wiec polityka "pure" (domyslna)
# zostawia sesje tylko wtedy, gdy WSZYSTKIE tury asystenta sa z tej listy.
# ---------------------------------------------------------------------------
KEEP_MODELS = [
    # Claude / Anthropic
    "anthropic/claude-opus-4.8",
    "auto/claude-opus",
    "anthropic/claude-sonnet-5",
    "anthropic/claude-opus-5",
    "kr/claude-sonnet-4.5",
    "claude-sonnet-5",
    "~anthropic/claude-opus-latest",
    "anthropic/claude-sonnet-4.6",
    "anthropic/claude-opus-4.7",
    # DeepSeek
    "deepseek/deepseek-v4.1-flash",
    "deepseek/deepseek-v4-pro",
    "deepseek/deepseek-v4-flash",
    "deepseek/deepseek-v4.1-flash-1017",
    "~deepseek/deepseek-v4-flash-latest",
    "deepseek/deepseek-v4-pro-0813",
    "deepseek/deepseek-v4-flash-0731",
    "deepseek-ai/deepseek-v4-pro",
    "deepseek-ai/deepseek-v4-flash",
]


def load_tool_schemas(path):
    """{nazwa: {description, parameters}} z cline_tools.json."""
    return json.load(open(path, encoding="utf-8"))


def openai_tools(schemas, names):
    return [
        {"type": "function", "function": {"name": n, **schemas[n]}}
        for n in names
        if n in schemas
    ]


def default_system_prompt(tpl_path, cwd, date):
    """Fallback, gdy sesja nie zapisala system_prompt."""
    tpl = Path(tpl_path).read_text(encoding="utf-8")
    return tpl.format(platform="linux", date=date, cwd=cwd)


def enc_args(d):
    """Argumenty wywolania -> dict o wartosciach bedacych STRINGAMI.

    Szablon Qwen3-Coder iteruje arguments|items i renderuje wartosc przez
    |string; parser qwen3coder_tool_parser dla parametrow typu array/object
    robi json.loads. Dlatego listy/slowniki kodujemy jako JSON (nie Python repr),
    a skalary zostawiamy jako tekst.

    Odporne na smieci w archiwum: input bywa dict, JSON-stringiem albo lista
    (stare protokoly) - wszystko sprowadzamy do dict.
    """
    if isinstance(d, str):
        try:
            d = json.loads(d)
        except json.JSONDecodeError:
            d = {}
    if not isinstance(d, dict):
        return {}
    out = {}
    for k, v in d.items():
        out[k] = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return out


def as_str(content):
    """tool_result.content bywa stringiem albo lista/slownikiem."""
    if isinstance(content, str):
        return content
    return json.dumps(content, ensure_ascii=False)


def wrap_user(text):
    t = (text or "").strip()
    if t.startswith("<user_input"):
        return t
    return f'<user_input mode="act">{t}</user_input>'


def blocks_to_messages(role, blocks, args_as, thinking_as):
    """Bloki jednej wiadomosci Cline -> lista wiadomosci w formacie OpenAI.

    Jedna wiadomosc Cline moze dac 0..n wiadomosci wyjsciowych:
      assistant z tool_use -> 1 wiadomosc assistant (tekst + thinking + tool_calls)
      user z tool_result   -> po jednej wiadomosci role=tool na kazdy wynik
    """
    text = "\n".join(
        b.get("text", "") for b in blocks if b.get("type") == "text"
    ).strip()
    thinking = "\n".join(
        b.get("thinking", "") for b in blocks if b.get("type") == "thinking"
    ).strip()
    calls, results = [], []
    for b in blocks:
        t = b.get("type")
        if t == "tool_use":
            calls.append(
                {
                    "id": b.get("id") or f"call_{len(calls)}",
                    "type": "function",
                    "function": {
                        "name": b.get("name"),
                        "arguments": enc_args(b.get("input") or {})
                        if args_as == "dict"
                        else json.dumps(b.get("input") or {}, ensure_ascii=False),
                    },
                }
            )
        elif t == "tool_result":
            results.append(
                {
                    "role": "tool",
                    "tool_call_id": b.get("tool_use_id"),
                    "name": b.get("name"),
                    "content": as_str(b.get("content")),
                }
            )

    out = []
    if role == "assistant":
        if text or calls:
            m = {"role": "assistant", "content": text}
            if thinking:
                if thinking_as == "think":
                    m["reasoning_content"] = thinking
                elif thinking_as == "text":
                    m["content"] = (f"Plan: {thinking}\n\n{text}").strip()
            if calls:
                m["tool_calls"] = calls
            out.append(m)
    else:  # user: tekst uzytkownika osobno, wyniki narzedzi osobno (role=tool)
        if text:
            out.append({"role": "user", "content": text})
        out.extend(results)
    return out, thinking


def total_chars(msgs):
    return sum(len(m.get("content") or "") for m in msgs)


def repair_msgs(msgs):
    """Naprawia lancuch narzedzi: kazde wywolanie MUSI miec wynik.

    Zwraca (msgs, powody) - obcina lekcje na PIERWSZYM zlamaniu spojnosci:
      * assistant z tool_calls bez kompletu wynikow (przerwana petla),
      * wiadomosc user/system w trakcie otwartej petli narzedzi,
      * koncowe pytanie user bez odpowiedzi.
    """
    reasons = []
    out, pending, open_idx = [], [], None
    for m in msgs:
        r = m.get("role")
        if r == "assistant":
            if pending:
                reasons.append("wywolania_bez_wyniku")
                out = out[:open_idx]
                break
            pending = [tc.get("id") for tc in (m.get("tool_calls") or [])]
            open_idx = len(out)
            out.append(m)
        elif r == "tool":
            if m.get("tool_call_id") in pending:
                pending.remove(m["tool_call_id"])
            else:
                reasons.append("osierocony_wynik")
                continue
            out.append(m)
        else:  # user / system
            if pending:
                reasons.append("przerwana_petla")
                out = out[:open_idx]
                break
            out.append(m)
    if pending:  # koncowa tura assistant z niekompletnymi wynikami
        reasons.append("wywolania_bez_wyniku")
        out = out[:open_idx]
    while out and out[-1]["role"] == "user":
        out = out[:-1]
    return out, reasons


def sanitize_window(msgs, tool_names, schemas):
    """Przycina lekcje do spojnego prefiksu wzgledem schematu narzedzi.

    Wywala (obcinajac, nie wyrzucajac calosci) przypadki, ktore NIE przejda
    kwalifikacji:
      * wywolanie narzedzia, ktorego nie ma w schemacie (np. bash, team_task,
        team_spawn_teammate - Cline ma narzedzia, ktorych nie ma cline_tools.json),
      * wywolanie bez wymaganych parametrow (puste arguments - stare protokoly),
      * wiszace wywolanie bez wyniku.
    """
    out, pending, open_idx = [], [], None
    for m in msgs:
        r = m.get("role")
        if r == "assistant":
            if pending:
                return out[:open_idx]
            for tc in (m.get("tool_calls") or []):
                fn = tc.get("function") or {}
                name = fn.get("name")
                if name not in tool_names:
                    return out[:open_idx] if open_idx is not None else out
                req = (schemas.get(name, {}).get("parameters") or {}).get("required") or []
                args = fn.get("arguments")
                if not isinstance(args, dict) or any(k not in args for k in req):
                    return out[:open_idx] if open_idx is not None else out
            pending = [tc.get("id") for tc in (m.get("tool_calls") or [])]
            open_idx = len(out)
            out.append(m)
        elif r == "tool":
            if m.get("tool_call_id") in pending:
                pending.remove(m["tool_call_id"])
            else:
                continue
            out.append(m)
        else:
            if pending:
                return out[:open_idx]
            out.append(m)
    if pending:
        return out[:open_idx]
    while out and out[-1]["role"] == "user":
        out = out[:-1]
    return out


def finalize_msgs(msgs):
    """Domkniecie: napraw lancuch i usun puste/nic nie wnoszace tury."""
    return repair_msgs(msgs)[0]


def make_token_counter(tok_path, tpl_path):
    """Zwraca (count, est):
      count(msgs, tools) -> dokladna liczba tokenow renderu (PRAWDZIWY szablon)
      est(msgs)          -> lista szacunkow tokenow PER WIADOMOSC (szybko, O(n))
    Bez est budowanie okien bylo O(n^2) renderow i trwalo minutami na 800-wiad.
    sesjach.
    """
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(str(tok_path), trust_remote_code=True)
    tok.chat_template = Path(tpl_path).read_text(encoding="utf-8")

    def count(msgs, tools):
        text = tok.apply_chat_template(
            msgs, tools=tools, tokenize=False, add_generation_prompt=False
        )
        return len(tok(text, add_special_tokens=False)["input_ids"])

    def est(msgs):
        out = []
        for m in msgs:
            n = len(tok(m.get("content") or "", add_special_tokens=False)["input_ids"]) + 6
            for tc in (m.get("tool_calls") or []):
                fn = tc.get("function") or {}
                args = fn.get("arguments")
                s = args if isinstance(args, str) else json.dumps(args or {}, ensure_ascii=False)
                n += len(tok(f"{fn.get('name')}\n{s}", add_special_tokens=False)["input_ids"]) + 12
            out.append(n)
        return out

    return count, est


def slice_msgs(msgs, budget_chars):
    """Tnie dluga sesje na WIELE lekcji (okien) - start na prawdziwej turze usera.

    Sesja agentowa potrafi miec 800 wiadomosci; obciecie jej do pierwszego okna
    wyrzucalo ~90% tresci. Okna zaczynaja sie na <user_input ...>, wiec kazda
    lekcja ma sensowny poczatek (pytanie/rozkaz). Zwraca okna BEZ systemu.
    """
    body = msgs[1:]
    starts = [
        i for i, m in enumerate(body)
        if m["role"] == "user" and str(m.get("content", "")).startswith("<user_input")
    ] or [0]

    windows, i, n = [], 0, len(body)
    while i < n:
        s = next((x for x in starts if x >= i), i)
        acc, j = 0, s
        while j < n:
            ln = len(body[j].get("content") or "")
            if acc + ln > budget_chars and j > s:
                break
            acc += ln
            j += 1
        windows.append(body[s:j])
        if j >= n:
            break
        i = j
    return windows


def make_windows(msgs, tools, count, est, max_tokens, min_msgs=4, margin=0.97):
    """DZIELI sesje na lekcje BEZ GUBIENIA TRESCI (kluczowe dla dlugich sesji).

    Wydajnosc: szacunki tokenow liczymy RAZ (est, O(n)), okna budujemy z sum
    szacunkow, a renderem (count) weryfikujemy TYLKO raz na okno. Naiwna wersja
    renderowala rosnacy kontekst po kazdej wiadomosci (O(n^2)) - minuty na sesje.

    Bez luk: indeks przesuwamy o liczbe wiadomosci FAKTYCZNIE uzytych, wiec to,
    co zostalo odciete na koncu okna, wchodzi do nastepnego okna.
    """
    sys_msg = msgs[0]
    body = msgs[1:]
    overhead = count([sys_msg], tools)
    budget = int(max_tokens * margin) - overhead
    ests = est(body)
    starts = [
        i for i, m in enumerate(body)
        if m["role"] == "user" and str(m.get("content", "")).startswith("<user_input")
    ] or [0]

    windows, i, n = [], 0, len(body)
    while i < n:
        s = next((x for x in starts if x >= i), i)
        acc, j = 0, s
        while j < n and acc + ests[j] <= budget:
            acc += ests[j]
            j += 1
        if j == s:
            j = s + 1
        # dopasowanie dokladne: cofaj ogon, az render zmiesci sie w limicie
        while True:
            cand = finalize_msgs([sys_msg] + body[s:j])
            if len(cand) <= min_msgs or count(cand, tools) <= max_tokens:
                break
            j -= 1
        if len(cand) > min_msgs and count(cand, tools) <= max_tokens:
            windows.append(cand)
            i = s + max(1, len(cand) - 1)
        else:
            i = s + 1
    return windows


def build_session(sess, schemas, args, system_tpl):
    """Sesja Cline -> (rekord | None, lista_trafien_odmow, powod_odrzucenia)."""
    raw = sess.get("messages") or []
    sys_prompt = (sess.get("system_prompt") or "").strip()
    cwd = sess.get("cwd") or "/opt/agent-finetune"
    origin = sess.get("origin") or {}
    date = (sess.get("started_at") or "2026-01-01")[:10]
    if not sys_prompt:
        sys_prompt = default_system_prompt(system_tpl, cwd, date)

    msgs = [{"role": "system", "content": sys_prompt}]
    used_tools, refusals, models = set(), [], {}
    for m in raw:
        role = m.get("role")
        blocks = [b for b in (m.get("content") or []) if isinstance(b, dict)]
        for b in blocks:
            if b.get("type") == "tool_use" and b.get("name") in schemas:
                used_tools.add(b["name"])
        if role == "assistant":
            info = m.get("modelInfo") or {}
            # UWAGA: Cline trzyma nazwe modelu w polu "id"
            # ({"id": "deepseek/deepseek-v4-flash", "provider": "cline"})
            mod = "?"
            if isinstance(info, dict):
                mod = info.get("model") or info.get("modelId") or info.get("id") or "?"
            models[mod] = models.get(mod, 0) + 1

        conv, thinking = blocks_to_messages(
            role, blocks, args.args_as, args.thinking_as
        )

        # --- CZYSZCZENIE ODMOW: tresc i blok "thinking" kazdej tury asystenta ---
        if role == "assistant":
            am = conv[0] if (conv and conv[0]["role"] == "assistant") else None
            hits = []
            for field, txt in (("content", (am or {}).get("content")),
                               ("thinking", thinking)):
                h = find_refusal(txt)
                if h:
                    hits.append((field, h))
            if hits:
                for field, h in hits:
                    refusals.append(
                        {
                            "session_id": sess.get("sessionId"),
                            "model": sess.get("model"),
                            "where": field,
                            "pattern": h[0],
                            "snippet": h[1],
                        }
                    )
                if args.refusal_mode == "drop":
                    return None, refusals, "refusal"
                if args.refusal_mode == "truncate":
                    break  # ucina sesje PRZED ta tura
                if args.refusal_mode == "sanitize":
                    # chirurgicznie: usun TYLKO linie z odmowa, reszte zostaw
                    if am is not None and am.get("content"):
                        am["content"], _ = sanitize_lines(am["content"])
                    if am is not None and am.get("reasoning_content"):
                        cleaned, _ = sanitize_lines(am["reasoning_content"])
                        if cleaned:
                            am["reasoning_content"] = cleaned
                        else:
                            am.pop("reasoning_content", None)
                    # czysta odmowa (pusto i bez wywolan) -> obetnij sesje tutaj
                    if am is None or (not (am.get("content") or "").strip()
                                      and not am.get("tool_calls")):
                        break
                # tryb "off": tylko raportujemy, nic nie zmieniamy

        # --- ODMOWY takze w wynikach narzedzi (opcjonalne: --scan-tools) ---
        if args.scan_tools:
            for tm in conv:
                if tm["role"] != "tool":
                    continue
                h = find_refusal(tm.get("content"))
                if h:
                    refusals.append(
                        {
                            "session_id": sess.get("sessionId"),
                            "model": sess.get("model"),
                            "where": "tool_result",
                            "pattern": h[0],
                            "snippet": h[1],
                        }
                    )
                    if args.refusal_mode == "drop":
                        return None, refusals, "refusal_tool"
                    tm["content"], _ = sanitize_lines(tm.get("content") or "")

        for cm in conv:
            if cm["role"] == "user" and "content" in cm:
                cm["content"] = wrap_user(cm["content"])
            if cm["role"] == "tool" and args.max_tool_chars:
                c = cm.get("content") or ""
                if len(c) > args.max_tool_chars:
                    cm["content"] = (
                        c[: args.max_tool_chars]
                        + f"\n... [obcieto: wynik narzedzia mial {len(c)} znakow]"
                    )
            msgs.append(cm)

    # --- FILTR MODELI: zostawiamy tylko wartosciowe modele (decyzja usera) ---
    dominant = max(models, key=models.get) if models else "?"
    if args.keep_models:
        keep = set(args.keep_models)
        if args.model_policy == "pure":
            # wszystkie tury asystenta musza byc z listy (zero slabej tresci)
            if any(mod not in keep for mod in models):
                return None, refusals, "model_not_allowed"
        elif args.model_policy == "dominant":
            if dominant not in keep:
                return None, refusals, "model_not_allowed"

    # --- narzedzia: polityka wobec drop-tools ---
    drop = set(args.drop_tools)
    if used_tools & drop and args.drop_tools_policy == "drop":
        return None, refusals, "uses_drop_tool"
    if args.drop_tools_policy == "strip":
        tool_names = [t for t in ALL_TOOLS if (t in used_tools) and t not in drop]
    else:  # "keep" (domyslnie): realne zachowanie > preferencja, zero zwisajacych wywolan
        tool_names = [t for t in ALL_TOOLS if t in used_tools]
    if not tool_names:
        return None, refusals, "no_tools"
    tools = openai_tools(schemas, tool_names)

    # --- PODZIAL NA LEKCJE: dlugie sesje tniemy (bez gubienia tresci) ---
    count = getattr(args, "count", None)
    est = getattr(args, "est", None)
    if count is not None and est is not None:
        windows = make_windows(msgs, tools, count, est, args.max_tokens,
                               min_msgs=max(4, args.min_messages))
    elif args.slice and args.max_chars and total_chars(msgs) > args.max_chars:
        windows = [finalize_msgs([msgs[0]] + w)
                   for w in slice_msgs(msgs, args.max_chars)]
    else:
        windows = [finalize_msgs(msgs)]

    # --- kazde okno -> osobna lekcja (z wlasnym systemem) ---
    records, win_reasons = [], {}
    for wi, m2 in enumerate(windows):
        m2 = sanitize_window(m2, tool_names, schemas)   # spojny prefiks
        while m2 and m2[-1]["role"] == "user":          # koncowe pytanie bez odpowiedzi
            m2 = m2[:-1]
        n_assist = sum(1 for m in m2 if m["role"] == "assistant")
        n_calls = sum(len(m.get("tool_calls") or []) for m in m2)
        n_results = sum(1 for m in m2 if m["role"] == "tool")
        why = None
        if n_assist < args.min_assistant_turns:
            why = "too_few_turns"
        elif n_calls < args.min_tool_calls:
            why = "too_few_tool_calls"
        elif n_results == 0:
            why = "no_tool_results"
        elif len(m2) < args.min_messages:
            why = "too_few_messages"
        if why:
            win_reasons[why] = win_reasons.get(why, 0) + 1
            continue
        records.append({
            "messages": m2,
            "tools": openai_tools(schemas, tool_names),
            "meta": {
                "id": sess.get("sessionId"),
                "source": "cline_session",
                "origin": origin.get("source"),
                "model_dominant": dominant,
                "models": models,
                "cwd": cwd,
                "window": wi,
                "n_windows": len(windows),
                "n_assistant_turns": n_assist,
                "n_tool_calls": n_calls,
                "n_tool_results": n_results,
                "tools": tool_names,
                "refusals_removed": len(refusals),
            },
        })

    if not records:
        return None, refusals, (max(win_reasons, key=win_reasons.get)
                               if win_reasons else "no_valid_window")
    return records, refusals, None


def iter_sessions(sessions_dir):
    for fp in sorted(glob.glob(os.path.join(str(sessions_dir), "*", "*.messages.json"))):
        try:
            yield fp, json.load(open(fp, encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as e:  # noqa: PERF203
            print(f"[!] pomijam {fp}: {e}", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description="Cline sessions -> lekcje treningowe")
    ap.add_argument("--sessions-dir", default=str(DEFAULT_SESSIONS))
    ap.add_argument("--out", default=str(ROOT / "dataset_cline/cline_lessons.jsonl"))
    ap.add_argument("--refusals-out", default=str(ROOT / "dataset_cline/refusals.jsonl"))
    ap.add_argument("--tools-json", default=str(DEFAULT_TOOLS_JSON))
    ap.add_argument("--system-tpl", default=str(DEFAULT_SYSTEM_TPL))
    ap.add_argument("--limit", type=int, default=0, help="0 = wszystkie sesje")
    ap.add_argument("--min-messages", type=int, default=6)
    ap.add_argument("--min-assistant-turns", type=int, default=2)
    ap.add_argument("--min-tool-calls", type=int, default=2)
    ap.add_argument("--max-chars", type=int, default=24_000,
                    help="budzet znakow na sesje (~3 znaki/token). DLUZSZE sa OBCINANE "
                    "do prefiksu, nie wyrzucane. 24000 ~= 8000 tokenow (--max-seq 8192).")
    ap.add_argument("--drop-tools", default="search_codebase,bash",
                    help="narzedzia, ktorych NIE chcemy uczyc (plik 17: search_codebase)")
    ap.add_argument("--drop-tools-policy", choices=["keep", "drop", "strip"],
                    default="keep",
                    help="keep (domyslnie): zostaw sesje i daj jej narzedzie, ktorego "
                    "naprawde uzywala (realne zachowanie); drop: odrzuc taka sesje; "
                    "strip: zostaw sesje bez narzedzia (UWAGA: zwisajace wywolania)")
    ap.add_argument("--refusal-mode",
                    choices=["sanitize", "truncate", "drop", "off"],
                    default="sanitize",
                    help="sanitize (domyslnie): usun TYLKO linie z odmowa, reszte "
                    "sesji zostaw; truncate: obetnij sesje przed odmowa; "
                    "drop: odrzuc cala sesje; off: tylko raportuj")
    ap.add_argument("--scan-tools", action="store_true",
                    help="skanuj takze wyniki narzedzi pod katem odmow")
    ap.add_argument("--keep-models", default=",".join(KEEP_MODELS),
                    help="lista zatwierdzonych modeli (domyslnie: Claude + DeepSeek). "
                    "Puste '' = bez filtra modeli.")
    ap.add_argument("--model-policy", choices=["pure", "dominant", "off"], default="pure",
                    help="pure (domyslnie): zostaw sesje tylko gdy WSZYSTKIE tury "
                    "asystenta sa z listy; dominant: wystarczy model dominujacy; "
                    "off: nie filtruj modeli")
    ap.add_argument("--thinking-as", choices=["text", "think", "drop"], default="text",
                    help="text (domyslnie): reasoning -> 'Plan: ...' w content (Qwen3-Coder "
                    "NIE jest modelem myslacym - patrz 19_QWEN_TRENING.txt); "
                    "think: pole reasoning_content (szablon zrobi  thinking); drop: pomin")
    ap.add_argument("--max-tool-chars", type=int, default=4000,
                    help="obetnij pojedynczy wynik narzedzia do tylu znakow (jak robi Cline). "
                    "Bez tego jeden dlugi output zjada caly budzet --max-chars.")
    ap.add_argument("--slice", action=argparse.BooleanOptionalAction, default=True,
                    help="dlugie sesje TNIIEMY na wiele lekcji (okna <= --max-chars), "
                    "zamiast obcinac do prefiksu (domyslnie TAK). --no-slice = stare zachowanie.")
    ap.add_argument("--tokenizer", default=str(ROOT / "models/qwen3-coder-30b-ablit"),
                    help="tokenizer do TWARDEGO liczenia tokenow ('' = tylko szacunek "
                    "po znakach - nie zalecane, szacunek ZAWIODL)")
    ap.add_argument("--max-tokens", type=int, default=8192,
                    help="twardy limit tokenow NA LEKCJE PO RENDERZE (musi = --max-seq w train.py)")
    ap.add_argument("--args-as", choices=["dict", "string"], default="dict")
    ap.add_argument("--stats", action="store_true")
    args = ap.parse_args()
    args.drop_tools = [t.strip() for t in args.drop_tools.split(",") if t.strip()]
    args.keep_models = [m.strip() for m in (args.keep_models or "").split(",") if m.strip()]
    if args.model_policy == "off":
        args.keep_models = []

    schemas = load_tool_schemas(args.tools_json)
    args.count = args.est = None
    if args.tokenizer:
        print(f"[tok] tokenizer: {args.tokenizer} (twardy limit {args.max_tokens} tok)")
        args.count, args.est = make_token_counter(
            args.tokenizer, ROOT / "scripts/qwen_chat_template.jinja"
        )
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.refusals_out).parent.mkdir(parents=True, exist_ok=True)

    stats, n_refusals = {}, 0
    kept = 0
    with open(args.out, "w", encoding="utf-8") as fo, \
            open(args.refusals_out, "w", encoding="utf-8") as fr:
        for i, (fp, sess) in enumerate(iter_sessions(args.sessions_dir)):
            if args.limit and i >= args.limit:
                break
            recs, refusals, why = build_session(sess, schemas, args, args.system_tpl)
            for r in refusals:  # audyt trafien odmow (zawsze)
                fr.write(json.dumps(r, ensure_ascii=False) + "\n")
            n_refusals += len(refusals)
            if not recs:
                stats[why] = stats.get(why, 0) + 1
                continue
            for rec in recs:
                fo.write(json.dumps(rec, ensure_ascii=False) + "\n")
                kept += 1

    print(f"lekcje (sesje) zapisane : {kept}  -> {args.out}")
    print(f"trafienia odmow (audyt) : {n_refusals} -> {args.refusals_out}")
    if args.stats:
        print("odrzucone powody:")
        for k, v in sorted(stats.items(), key=lambda kv: -kv[1]):
            print(f"    {k}: {v}")


if __name__ == "__main__":
    main()
