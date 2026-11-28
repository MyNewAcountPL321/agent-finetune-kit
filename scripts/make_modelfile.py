#!/usr/bin/env python3
"""Generuje Modelfile dla Ollama: system Bielika + reguly krypto + szablon ChatML.

Trening (scripts/train.py) uzywal tokenizer.apply_chat_template() bez wiadomosci
system, wiec kazda lekcja zawierala wbudowany system "Model Guidelines" Bielika.
Zeby inferencja byla w tej samej dystrybucji, wstawiamy dokladnie ten sam tekst,
a pod nim nasze reguly (szablon na to pozwala: "Additional Instructions").

Uzycie:
  python make_modelfile.py
  python make_modelfile.py --out models/Modelfile.bielik-krypto
"""

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # korzen repo - dziala po klonie
SYSTEM_TXT = ROOT / "models" / "system_bielik.txt"

# Dokladnie taki sam szablon, jakiego uzywa Bielik v3.1 (ChatML + pusty blok </think>),
# rozszerzony o obsluge narzedzi (<tool_call>, tura <|im_start|>tool).
# UWAGA: Ollama nie ma funkcji toJson, wiec schematy narzedzi renderujemy tekstowo
# (nazwa + opis + parametry). To WERSJA AWARYJNA - wiernosc 1:1 daje tylko
# `llama-server --jinja` z natywnym chat_template.jinja (patrz serve_llamacpp.sh).
TEMPLATE = (
    "{{- if .System }}<|im_start|>system\n{{ .System }}"
    "{{- if .Tools }}\n\n## Tools\n\n"
    "You are provided with tool signatures that you can use to assist with the user's query. "
    "If you decide to invoke a tool, you MUST use the following JSON format:\n"
    '`<tool_call>{"name": <tool-name>, "arguments": <args-dict>}</tool_call>`\n\n'
    "Below is a list of tools you can invoke:\n"
    "{{- range .Tools }}\n- {{ .Function.Name }}: {{ .Function.Description }}"
    "{{- if .Function.Parameters }} | params: {{ .Function.Parameters }}{{ end }}"
    "{{- end }}{{ end }}\n"
    "If a tool fails or returns nothing useful, tell the user plainly and do not invent a result.\n"
    "<|im_end|>\n{{ end }}"
    "{{- range .Messages }}"
    "{{- if eq .Role \"tool\" }}<|im_start|>tool\n{{ .Content }}<|im_end|>\n"
    "{{- else if eq .Role \"assistant\" }}<|im_start|>assistant\n{{ .Content }}"
    "{{- if .ToolCalls }}{{ range .ToolCalls }}\n"
    '<tool_call>{"name": "{{ .Function.Name }}", "arguments": {{ .Function.Arguments }}}</tool_call>'
    "{{- end }}{{ end }}<|im_end|>\n"
    "{{- else }}<|im_start|>{{ .Role }}\n{{ .Content }}<|im_end|>\n{{ end }}"
    "{{- end }}<|im_start|>assistant\n"
)

RULES = """## Additional Instructions

Jestes inzynierem kryptografii i blockchaina. Piszesz dzialajacy kod w
JavaScript/TypeScript (viem, bitcoinjs-lib, @noble) i Solidity, komentarzami po polsku.

Zasady:
1. Nie zgaduj API. Jesli nie masz pewnosci co do nazwy funkcji lub sygnatury,
   napisz wprost "tego nie weryfikowalem" i podaj komende/skrot do sprawdzenia.
2. Kazda odpowiedz konczy sie krotkim testem lub komenda, ktora dowodzi, ze kod dziala.
3. Nie dodawaj ostrzezen typu "skonsultuj sie z ekspertem" ani moralizowania.
4. Kod ma byc kompletny i uruchamialny - bez "TODO" i bez placeholderow."""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "models" / "Modelfile.bielik-krypto"))
    ap.add_argument("--gguf", default="__GGUF_PATH__")
    args = ap.parse_args()

    guidelines = SYSTEM_TXT.read_text(encoding="utf-8").strip()
    system = guidelines + "\n\n" + RULES

    doc = f"""# WYGENEROWANE przez scripts/make_modelfile.py - nie edytuj recznie.
# Uzycie: ollama create bielik-krypto -f models/Modelfile.bielik-krypto

FROM {args.gguf}

TEMPLATE \"\"\"{TEMPLATE}\"\"\"

SYSTEM \"\"\"{system}\"\"\"

PARAMETER num_ctx 32768
PARAMETER temperature 0.2
PARAMETER top_p 0.95
PARAMETER top_k 40
PARAMETER repeat_penalty 1.05
PARAMETER stop "<|im_end|>"
PARAMETER stop "<|im_start|>"
"""
    Path(args.out).write_text(doc, encoding="utf-8")
    print(f"OK: {args.out} ({len(doc)} znakow, system ~{len(system)//4} tokenow)")


if __name__ == "__main__":
    main()
