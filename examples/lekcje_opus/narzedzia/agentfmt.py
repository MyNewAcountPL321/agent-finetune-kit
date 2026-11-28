"""Format kanoniczny lekcji agentowych/wieloturowych + renderery.

Kanoniczny rekord (JSONL):
{
  "id": "agent_ripemd160_openssl3",
  "kind": "agent" | "multiturn",
  "system": "<opcjonalny prompt systemowy>",
  "tools": ["read_file", "execute_command", ...],      # tylko dla kind=agent
  "turns": [
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "tekst (moze byc pusty)", "call": {"name": "...", "args": {...}}},
    {"role": "tool", "name": "...", "content": "PRAWDZIWY wynik"},
    ...,
    {"role": "assistant", "content": "odpowiedz koncowa"}           # bez "call"
  ],
  "meta": {...}
}
Jedno wywolanie narzedzia na ture asystenta (wymog Cline; w natywnym tez czytelniej).
"""

import json

TOOL_SCHEMAS = {
    "read_file": {
        "description": "Czyta plik z workspace i zwraca jego zawartosc.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Sciezka wzgledem katalogu projektu",
                }
            },
            "required": ["path"],
        },
    },
    "write_to_file": {
        "description": "Zapisuje CALY plik (tworzy lub nadpisuje).",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
            "required": ["path", "content"],
        },
    },
    "list_files": {
        "description": "Listuje pliki w katalogu.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "recursive": {"type": "boolean"},
            },
            "required": ["path"],
        },
    },
    "search_files": {
        "description": "Przeszukuje pliki regexem; zwraca dopasowania z kontekstem.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "regex": {"type": "string"},
                "file_pattern": {"type": "string", "description": "glob, np. *.cjs"},
            },
            "required": ["path", "regex"],
        },
    },
    "execute_command": {
        "description": "Uruchamia komende powloki w katalogu projektu i zwraca stdout+stderr.",
        "parameters": {
            "type": "object",
            "properties": {"command": {"type": "string"}},
            "required": ["command"],
        },
    },
    "ask_followup_question": {
        "description": "Zadaje uzytkownikowi pytanie, gdy brakuje decyzji lub informacji.",
        "parameters": {
            "type": "object",
            "properties": {"question": {"type": "string"}},
            "required": ["question"],
        },
    },
}


def openai_tools(names):
    return [
        {"type": "function", "function": {"name": n, **TOOL_SCHEMAS[n]}} for n in names
    ]


def validate(rec):
    errs = []
    turns = rec.get("turns") or []
    if not turns or turns[0]["role"] != "user":
        errs.append("pierwsza tura musi byc user")
    if turns and (turns[-1]["role"] != "assistant" or turns[-1].get("call")):
        errs.append("ostatnia tura musi byc koncowa odpowiedzia asystenta (bez call)")
    tools = set(rec.get("tools") or [])
    pending = None
    for i, t in enumerate(turns):
        r = t["role"]
        if r not in ("user", "assistant", "tool"):
            errs.append(f"#{i}: zla rola {r}")
        if pending and r != "tool":
            errs.append(f"#{i}: po wywolaniu {pending} musi przyjsc wynik narzedzia")
        if r == "assistant" and t.get("call"):
            c = t["call"]
            if c["name"] not in tools:
                errs.append(f"#{i}: narzedzie {c['name']} nie jest w tools")
            req = TOOL_SCHEMAS[c["name"]]["parameters"]["required"]
            missing = [k for k in req if k not in c["args"]]
            if missing:
                errs.append(f"#{i}: brak argumentow {missing}")
            pending = c["name"]
        elif r == "tool":
            if not pending:
                errs.append(f"#{i}: wynik narzedzia bez wywolania")
            elif t["name"] != pending:
                errs.append(f"#{i}: wynik {t['name']} != wywolanie {pending}")
            if not t["content"].strip():
                errs.append(f"#{i}: pusty wynik narzedzia")
            pending = None
        if (
            r in ("user", "assistant")
            and not t.get("call")
            and not t["content"].strip()
        ):
            errs.append(f"#{i}: pusta tresc")
    if rec["kind"] == "agent" and not any(t.get("call") for t in turns):
        errs.append("lekcja agentowa bez zadnego wywolania narzedzia")
    return errs


def to_native(rec):
    """messages + tools dla tokenizer.apply_chat_template(messages, tools=tools) (Bielik v3.1)."""
    msgs = []
    if rec.get("system"):
        msgs.append({"role": "system", "content": rec["system"]})
    n = 0
    for t in rec["turns"]:
        if t["role"] == "assistant" and t.get("call"):
            n += 1
            msgs.append(
                {
                    "role": "assistant",
                    "content": t["content"],
                    "tool_calls": [
                        {
                            "id": f"call_{n}",
                            "type": "function",
                            "function": {
                                "name": t["call"]["name"],
                                "arguments": t["call"]["args"],
                            },
                        }
                    ],
                }
            )
        elif t["role"] == "tool":
            msgs.append(
                {
                    "role": "tool",
                    "tool_call_id": f"call_{n}",
                    "name": t["name"],
                    "content": t["content"],
                }
            )
        else:
            msgs.append({"role": t["role"], "content": t["content"]})
    out = {
        "messages": msgs,
        "meta": {**rec.get("meta", {}), "id": rec["id"], "format": "native"},
    }
    if rec.get("tools"):
        out["tools"] = openai_tools(rec["tools"])
    return out


def _xml_call(name, args):
    body = "".join(
        f"<{k}>{v if not isinstance(v, bool) else str(v).lower()}</{k}>\n"
        for k, v in args.items()
    )
    return f"<{name}>\n{body}</{name}>"


def _cline_header(name, args):
    if "path" in args:
        return f"[{name} for '{args['path']}'] Result:"
    if name == "execute_command":
        return f"[{name} for '{args['command']}'] Result:"
    return f"[{name}] Result:"


def to_cline(rec):
    """Protokol tekstowy Cline: wywolanie jako XML w tresci asystenta, wynik jako tura user."""
    msgs = []
    if rec.get("system"):
        msgs.append({"role": "system", "content": rec["system"]})
    last = None
    for t in rec["turns"]:
        if t["role"] == "assistant" and t.get("call"):
            c = t["call"]
            last = c
            text = (
                t["content"].strip() + "\n\n" if t["content"].strip() else ""
            ) + _xml_call(c["name"], c["args"])
            msgs.append({"role": "assistant", "content": text})
        elif t["role"] == "tool":
            msgs.append(
                {
                    "role": "user",
                    "content": _cline_header(last["name"], last["args"])
                    + "\n"
                    + t["content"],
                }
            )
        elif t["role"] == "assistant" and rec["kind"] == "agent":
            msgs.append(
                {
                    "role": "assistant",
                    "content": "<attempt_completion>\n<result>\n"
                    + t["content"].strip()
                    + "\n</result>\n</attempt_completion>",
                }
            )
        else:
            msgs.append({"role": t["role"], "content": t["content"]})
    return {
        "messages": msgs,
        "meta": {**rec.get("meta", {}), "id": rec["id"], "format": "cline_xml"},
    }


if __name__ == "__main__":
    import sys

    for line in open(sys.argv[1], encoding="utf-8"):
        r = json.loads(line)
        print(r["id"], validate(r) or "OK")
