"""Format kanoniczny v2 lekcji agentowych - zgodny z sesjami Cline (tool_use / tool_result / thinking).

Rekord kanoniczny (JSONL):
{
  "id": "...", "kind": "agent" | "multiturn",
  "cwd": "/home/dev/projekt",                     # katalog roboczy (sciezki absolutne jak w Cline)
  "tools": ["run_commands", "editor", "read_files", "ask_question"],
  "turns": [
    {"role": "user", "content": "..."},           # opakowywane w <user_input mode="act">...</user_input>
    {"role": "assistant", "thinking": "...", "content": "tekst (moze byc pusty)",
     "calls": [{"name": "run_commands", "args": {...}}, ...]},     # 0..n wywolan (rownolegle)
    {"role": "tool", "name": "run_commands", "content": <list|str>},  # jeden wynik na wywolanie, w tej kolejnosci
    ...
    {"role": "assistant", "thinking": "...", "content": "podsumowanie"}   # koniec: bez calls
  ]
}
Ksztalty wynikow jak w Cline (z prawdziwej sesji):
  run_commands / read_files: lista {"query", "result", "success"}; blad komendy: result zaczyna sie od
    "[Command exited with code N]\\n", success=false
  editor / ask_question: string (editor: JSON {"query","result","success"[, "error"]})
"""

import json

TOOL_SCHEMAS = {
    "run_commands": {
        "description": "Run one or more shell commands in the working directory. Independent commands can be batched.",
        "parameters": {
            "type": "object",
            "properties": {"commands": {"type": "array", "items": {"type": "string"}}},
            "required": ["commands"],
        },
    },
    "read_files": {
        "description": "Read one or more files (optionally a line range). Returns numbered lines.",
        "parameters": {
            "type": "object",
            "properties": {
                "files": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string"},
                            "start_line": {"type": "integer"},
                            "end_line": {"type": "integer"},
                        },
                        "required": ["path"],
                    },
                }
            },
            "required": ["files"],
        },
    },
    "editor": {
        "description": "Create a file (path + new_text), replace text (old_text -> new_text) or insert at insert_line.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "new_text": {"type": "string"},
                "old_text": {"type": "string"},
                "insert_line": {"type": "integer"},
            },
            "required": ["path", "new_text"],
        },
    },
    "ask_question": {
        "description": "Ask the user a question with suggested answer options.",
        "parameters": {
            "type": "object",
            "properties": {
                "question": {"type": "string"},
                "options": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["question", "options"],
        },
    },
    "fetch_web_content": {
        "description": "Fetch web pages and answer a prompt about each.",
        "parameters": {
            "type": "object",
            "properties": {
                "requests": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "url": {"type": "string"},
                            "prompt": {"type": "string"},
                        },
                        "required": ["url", "prompt"],
                    },
                }
            },
            "required": ["requests"],
        },
    },
}


import os as _os
_TOOLS_JSON = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "cline_tools.json")
if _os.path.exists(_TOOLS_JSON):  # definicje 1:1 z cline_ref (nadpisuja przyblizone powyzej)
    TOOL_SCHEMAS = json.load(open(_TOOLS_JSON, encoding="utf-8"))
ACT_TOOLS = ["read_files", "search_codebase", "run_commands", "fetch_web_content", "editor", "ask_question"]


def openai_tools(names):
    return [
        {"type": "function", "function": {"name": n, **TOOL_SCHEMAS[n]}} for n in names
    ]


def validate(rec):
    errs, turns = [], rec.get("turns") or []
    tools = set(rec.get("tools") or [])
    if not turns or turns[0]["role"] != "user":
        errs.append("pierwsza tura musi byc user")
    if turns and (turns[-1]["role"] != "assistant" or turns[-1].get("calls")):
        errs.append("ostatnia tura: koncowa odpowiedz asystenta bez calls")
    pending = []
    for i, t in enumerate(turns):
        r = t["role"]
        if r not in ("user", "assistant", "tool"):
            errs.append(f"#{i}: zla rola {r}")
        if pending and r != "tool":
            errs.append(f"#{i}: brakuje wynikow dla {pending}")
        if r == "assistant":
            for c in t.get("calls") or []:
                if c["name"] not in tools:
                    errs.append(f"#{i}: {c['name']} spoza tools")
                miss = [
                    k
                    for k in TOOL_SCHEMAS[c["name"]]["parameters"]["required"]
                    if k not in c["args"]
                ]
                if miss:
                    errs.append(f"#{i}: {c['name']} bez {miss}")
                if c["name"] == "editor" and len(c["args"].get("new_text", "")) > 6000:
                    errs.append(f"#{i}: editor new_text > 6000 znakow (Cline odrzuca)")
            pending = [c["name"] for c in t.get("calls") or []]
            if not pending and not t["content"].strip():
                errs.append(f"#{i}: pusta odpowiedz bez narzedzi")
        elif r == "tool":
            if not pending:
                errs.append(f"#{i}: wynik bez wywolania")
            elif t["name"] != pending[0]:
                errs.append(f"#{i}: wynik {t['name']} != {pending[0]}")
            else:
                pending.pop(0)
        elif r == "user" and not t["content"].strip():
            errs.append(f"#{i}: pusta wiadomosc usera")
    if rec["kind"] == "agent" and not any(t.get("calls") for t in turns):
        errs.append("lekcja agentowa bez narzedzi")
    return errs


def _user(text, wrap):
    return f'<user_input mode="act">{text}</user_input>' if wrap else text


def to_native(rec, system=None, wrap_user=True, thinking_as_text=False):
    """messages + tools pod tokenizer.apply_chat_template(messages, tools=tools) (Bielik v3.1).
    thinking -> pole reasoning_content (szablon renderuje <think>...</think>); thinking_as_text=True
    zamiast tego dokleja '▶ Thinking: ...' na poczatku tresci (tylko gdy klient nie obsluguje reasoning).
    """
    msgs = [{"role": "system", "content": system}] if system else []
    n = 0
    for t in rec["turns"]:
        if t["role"] == "user":
            msgs.append({"role": "user", "content": _user(t["content"], wrap_user)})
        elif t["role"] == "assistant":
            m = {"role": "assistant", "content": t["content"]}
            th = t.get("thinking", "").strip()
            if th and thinking_as_text:
                m["content"] = f"▶ Thinking: {th}\n\n" + t["content"]
            elif th:
                m["reasoning_content"] = th
            if t.get("calls"):
                m["tool_calls"] = []
                for c in t["calls"]:
                    n += 1
                    m["tool_calls"].append(
                        {
                            "id": f"call_{n}",
                            "type": "function",
                            "function": {"name": c["name"], "arguments": c["args"]},
                        }
                    )
                m["_ids"] = [tc["id"] for tc in m["tool_calls"]]
            msgs.append(m)
        else:
            owner = next(
                x for x in reversed(msgs) if x["role"] == "assistant" and x.get("_ids")
            )
            cid = owner["_ids"][
                sum(1 for x in msgs[msgs.index(owner) + 1 :] if x["role"] == "tool")
            ]
            content = (
                t["content"]
                if isinstance(t["content"], str)
                else json.dumps(t["content"], ensure_ascii=False)
            )
            msgs.append(
                {
                    "role": "tool",
                    "tool_call_id": cid,
                    "name": t["name"],
                    "content": content,
                }
            )
    for m in msgs:
        m.pop("_ids", None)
    out = {
        "messages": msgs,
        "meta": {
            **rec.get("meta", {}),
            "id": rec["id"],
            "format": "native_cline_tools",
        },
    }
    if rec.get("tools"):
        out["tools"] = openai_tools(rec["tools"])
    return out


if __name__ == "__main__":
    import sys

    for line in open(sys.argv[1], encoding="utf-8"):
        r = json.loads(line)
        print(r["id"], validate(r) or "OK")
