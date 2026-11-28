"""Renderuje rekord natywny przez PRAWDZIWY chat_template.jinja Bielika (emulacja transformers)."""

import json, os, sys
from datetime import datetime
import jinja2
from jinja2 import nodes
from jinja2.ext import Extension, loopcontrols
from jinja2.sandbox import ImmutableSandboxedEnvironment

BIELIK_DIR = os.environ.get('BIELIK_DIR', 'models/Bielik-11B-v3.1-Instruct')
TPL = os.path.join(BIELIK_DIR, 'chat_template.jinja')
CFG = os.path.join(BIELIK_DIR, 'tokenizer_config.json')


class Generation(Extension):
    """{% generation %}...{% endgeneration %} jak AssistantTracker w transformers: zbiera spany asystenta."""

    tags = {"generation"}

    def __init__(self, env):
        super().__init__(env)
        env.extend(spans=[])

    def parse(self, parser):
        lineno = next(parser.stream).lineno
        body = parser.parse_statements(["name:endgeneration"], drop_needle=True)
        return nodes.CallBlock(self.call_method("_gen"), [], [], body).set_lineno(
            lineno
        )

    def _gen(self, caller):
        out = caller()
        self.environment.spans.append(out)
        return out


def _raise(msg):
    raise jinja2.exceptions.TemplateError(msg)


def _tojson(x, ensure_ascii=False, indent=None, separators=None, sort_keys=False):
    return json.dumps(
        x,
        ensure_ascii=ensure_ascii,
        indent=indent,
        separators=separators,
        sort_keys=sort_keys,
    )


def make_env():
    env = ImmutableSandboxedEnvironment(
        trim_blocks=True, lstrip_blocks=True, extensions=[Generation, loopcontrols]
    )
    env.filters["tojson"] = _tojson
    env.globals["raise_exception"] = _raise
    env.globals["strftime_now"] = lambda f: datetime.now().strftime(f)
    return env


def render(rec, env=None, tpl_src=None):
    env = env or make_env()
    cfg = json.load(open(CFG))
    tok = lambda k: (
        (cfg.get(k) or {}).get("content")
        if isinstance(cfg.get(k), dict)
        else cfg.get(k)
    )
    env.spans.clear()
    t = env.from_string(tpl_src or open(TPL, encoding="utf-8").read())
    text = t.render(
        messages=rec["messages"],
        tools=rec.get("tools"),
        add_generation_prompt=False,
        bos_token=tok("bos_token") or "",
        eos_token=tok("eos_token") or "",
    )
    return text, list(env.spans)


if __name__ == "__main__":
    for line in open(sys.argv[1], encoding="utf-8"):
        r = json.loads(line)
        text, spans = render(r)
        print(
            text
            if "-v" in sys.argv
            else f"{r['meta']['id']}: {len(text)} znakow, spanow asystenta={len(spans)}"
        )
