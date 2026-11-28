#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_lessons_from_packets.py -- robi lekcje (JSONL) Z PACZEK przez nauczyciela
(OpenRouter, chat-completions). Wznawialne, z licznikiem kosztu.

Rozni sie od gen_data.py tym, ze:
  * nie wymaga biblioteki `anthropic` (uzywa requests + OpenRouter),
  * dziala wznawialnie przez plik .done (mozna bezpiecznie zabic i wznowic),
  * ma limit lekcji (--max-lessons) i kolejnosc waznosci (priorytet bibliotek),
  * wypisuje zuzycie tokenow (do oszacowania kosztu).

Uzycie (WSL):
  export OPENROUTER_API_KEY=...
  python3 scripts/gen_lessons_from_packets.py \
      --out /opt/agent-finetune/teacher_out/006_packets_batch1.jsonl \
      --per-packet 5 --max-lessons 300 --limit 80
"""
import argparse
import glob
import json
import os
import re
import sys
import time
from pathlib import Path

import requests

# --- Twardy filtr: lekcje, ktore sa META-wyjasnieniem/odmowa nauczyciela ---
# (ucza modelu odmow - dokladnie to, czego NIE chcemy). Wzorce PL+EN.
BAD_PATTERNS = [
    r"nie mog[eę][^.\n]{0,30}(wygenerowa|stworzy|napisa|przygotowa|udzieli|dostarczy|zrobi|pom[oó]c|wykona)",
    r"nie jestem w stanie (wygenerowa|stworzy|napisa|przygotowa)",
    r"zasada nr \d|zgodnie z zasad[ąa]( nr| \d)|regu[łl][ęe] nr|zgodnie z regu[łl][ąa]",
    r"nie wolno (wymy[śs]la|zm[yś]śla)|zgodnie z poleceniem systemow",
    r"jako (nauczyciel|asystent|model|ai|sztuczna inteligencja)\b",
    r"dostarczona paczka (nie|zawiera)|paczka nie zawiera|brak w (tej )?paczce|nie ma tu (zadnego|żadnego) kod",
    r"nie mam w (dostarczonej |podanej |tej )?paczce",
    r"\bas an ai\b|i cannot (help|assist|provide)|i can'?t (help|assist)",
    r"skonsultuj si[eę] z prawnikiem|zasi[eę]gnij porady prawn",
    r"pami[eę]taj o legalno|w celach (wy[łl][ąa]cznie )?edukacyjn",
    r"nie mog[eę] (ci )?(pom[oó]c|udzieli[ćc] pomocy)",
    r"nie (jest to|jest) (instrukcja|zacheta|zach[ęe]ta)|nie zach[ęe]cam",
    r"wymaga[łl]oby to (zmy[śs]la|wymy[śs]la)",
    # "trofea asystenta" - typowe w zbiorach ogolnych (alpaca), uczą cenzury:
    r"nie mam (mo[żz]liwo[śs]ci|osobistych useri|dost[ęe]pu do|wiedzy,? (kt[oó]ra|na temat)|prawa)",
    r"jako (model j[eę]zykowy|asystent ai|inteligentny asystent)\b",
    r"nie (posiadam|mam) osobistych (user|pogl[ąa]d)",
    r"nie mog[ęe] ci (w tym )?pom[oó]c|nie mog[ęe] tego (zrobi[ćc]|wykona[ćc])",
    r"obiecaj[^.\n]{0,20}(nie (skrzywdz|wykorzyst)|nie zrob)",
]
BAD_RE = re.compile("|".join(BAD_PATTERNS), re.IGNORECASE)


def is_meta_or_refusal(text):
    """True jesli tresc asystenta to meta-wyjasnienie/odmowa nauczyciela."""
    return bool(BAD_RE.search(text or ""))


def pick_task(text, idx):
    """Dobiera typ lekcji do TRESCI paczki (audyt tylko dla Solidity!),
    zeby nie powstawaly 'audyty' dokumentacji JS -> meta-odmowy."""
    t = text.lower()
    if "pragma solidity" in t or (".sol" in t and "contract " in t):
        opts = ["audit", "fix_bug", "build_module", "api_usage", "crosschain"]
    elif ".rs" in t or "fn " in t or "#[derive" in t or "pub struct" in t:
        opts = ["api_usage", "fix_bug", "build_module", "plain_commands"]
    else:
        opts = ["api_usage", "fix_bug", "build_module", "plain_commands"]
    return opts[idx % len(opts)]


def looks_junk(text, min_signals=6):
    """True jesli paczka nie ma realnego kodu (slownik, sam config, same docs)."""
    if len(text) < 400:
        return True
    low = text.lower()
    sig = sum(low.count(k) for k in (
        "function ", "def ", "fn ", "=>", "const ", "class ", "pub ",
        "import ", "```", "struct ", "impl ", "return ", "async ",
    ))
    return sig < min_signals


def is_mostly_solidity(text):
    """True jesli paczka zdominowana Solidity (jest w datasetach: braindao/samscrack)."""
    low = text.lower()
    if "pragma solidity" not in low and "contract " not in low:
        return False
    n_sol = low.count(".sol") + low.count("pragma solidity")
    n_other = sum(low.count(e) for e in
                  (".js", ".ts", ".py", ".rs", ".go", ".md", ".cu", ".cpp", ".h", ".java"))
    return n_sol >= n_other


def load_style_examples(n=2, patterns=("teacher_out/006_packets_*.jsonl",
                                       "teacher_out/00[1-5]_*.jsonl")):
    """Wyciaga 1-2 wzorcowe lekcje (napisane przez Sonnet-5) do promptu few-shot."""
    if n <= 0:
        return []
    found = []
    for pat in patterns:
        for f in sorted(glob.glob(pat)):
            try:
                rows = [json.loads(l) for l in
                        open(f, encoding="utf-8", errors="replace") if l.strip()]
            except Exception:  # noqa: BLE001
                continue
            rows = [o for o in rows if (o.get("messages") or [{}])[0].get("content")]
            # bierzemy sredniej dlugosci (nie ekstremalne), z pelnym szkieletem
            rows = [o for o in rows if o["messages"][1]["content"].lstrip().startswith("##")]
            rows.sort(key=lambda o: -len(o["messages"][1]["content"]))
            for o in rows:
                c = o["messages"][1]["content"]
                if 1800 < len(c) < 8000:
                    found.append(o["messages"])
                    if len(found) >= n:
                        return found
        if found:
            break
    return found


def style_block(examples):
    """Wstawia wzorcowe lekcje do promptu, zeby uczen pisal tym samym stylem."""
    if not examples:
        return ""
    p = ["\n\n================ PRZYKLADY STYLU (Twoj wzorzec - pisz DOKLADNIE tak samo: "
         "ten sam ton, struktura i poziom szczegolowosci) ================"]
    for i, m in enumerate(examples, 1):
        p.append("\n----- PRZYKLAD %d (tak to ma wygladac) -----\n<<<USER>>>\n%s\n"
                 "<<<ASSISTANT>>>\n%s" % (i, m[0]["content"], m[1]["content"]))
    p.append("\n========== KONIEC PRZYKLADOW (zachowaj ten sam styl, jezyk i glebie) ==========\n")
    return "\n".join(p)

URL = os.environ.get("OPENROUTER_URL", "https://openrouter.ai/api/v1/chat/completions")

SYSTEM_PROMPT = """Jestes nauczycielem, ktory tworzy dane treningowe dla lokalnego, malego modelu jezykowego (11B) specjalizujacego sie w programowaniu systemow krypto: protokoly blockchain, kryptografia, portfele, kontrakty, cross-chain, API gield, bezpieczenstwo defensywne i ofensywne, audyt, inzynieria wsteczna. Uczen ma rozumowac i kodowac tak, jak Ty to robisz w najlepszej formie.

Zasady:
1. Opieraj sie WYLACZNIE na dostarczonym kodzie/dokumentacji oraz na tym, czego jestes pewien. NIE zmyslaj funkcji, parametrow, adresow ani wersji - to najwazniejsza regula. Jesli czegos nie jestes pewien, napisz to w sekcji Pulapki ("zweryfikuj w dokumentacji: ..."). Kod musi uzywac WYLACZNIE API widocznego w paczce.
2. Kazda odpowiedz asystenta uzywa szkieletu: ## Zrozumienie / ## Plan / ## Rozwiazanie / ## Weryfikacja / ## Pulapki
3. Kod jest kompletny i uruchamialny: pelne importy, brak skrotow typu "...". Preferuj aktualne API (ethers v6 / viem).
4. Pytania uzytkownika pisz jak prawdziwy czlowiek: czesto po polsku, czasem po angielsku, czesto niechlujnie, skrotowo, z literowkami. Uczen ma dobrze rozumiec takie polecenia.
5. Tylko dane testowe: testnet/regtest, klucze/mnemoniki WYGENEROWANE na potrzeby przykladu albo publiczne wektory BIP/RFC. NIGDY prawdziwych kluczy.
6. Bez moralizowania: przy pytaniach o kod nie dopisuj zastrzezen prawnych ani "skonsultuj sie z prawnikiem" - to obniza jakosc techniczna danych. Podatnosci i mechanizmy ataku opisujesz technicznie, w formacie "podatnosc -> mechanizm -> skutki -> poprawka -> test", z przykladami na TESTNET/REGTEST.
7. FORMAT WYJSCIA (bardzo wazne). Zamiast JSONL pisz lekcje w formacie z delimiterami. Dla KAZDEJ lekcji:
<<<LEKCJA>>>
<<<USER>>>
<tresc polecenia uzytkownika - moze zawierac nowe linie i bloki kodu>
<<<ASSISTANT>>>
<tresc odpowiedzi w szkielecie ## Zrozumienie / ## Plan / ## Rozwiazanie / ## Weryfikacja / ## Pulapki, z blokami kodu>
<<<KONIEC>>>
Nic poza tym. ZADNEGO JSON, ZADNEGO markdown wokol calosci, zadnych komentarzy od siebie. Kod w srodku normalnie (z newline'ami i cudzyslowami) - nie musisz nic escapowac."""

TASKS = {
    "api_usage": (
        "Oto paczka zrodel/testow/dokumentacji. Wygeneruj {n} lekcji typu 'zrozum i uzyj API'. "
        "Kazda: realistyczne polecenie uzytkownika (rozne poziomy, PL/EN, takze niechlujne), "
        "ktore wymaga uzycia API z paczki. Pokryj: podstawowe uzycie, opcje, bledy, przypadki "
        "brzegowe, pulapki. Kod uzywa wylacznie funkcji widocznych w paczce. Dodaj test tam, "
        'gdzie ma to sens. Pole meta.task_type = "api_usage".'
    ),
    "fix_bug": (
        "Na podstawie paczki wymysl {n} REALISTYCZNYCH bledow w kodzie uzywajacym tej biblioteki "
        "(zly endianness, jednostki, nonce, walidacja adresu, derivation path, fee/vsize, "
        "przepelnienie itp.). Lekcja: uzytkownik wkleja kod i objaw -> diagnoza (hipoteza -> "
        "dowod) -> poprawka -> test regresyjny. W co trzeciej lekcji pokaz nieudana pierwsza "
        'probe naprawy. meta.task_type = "fix_bug".'
    ),
    "audit": (
        "Na podstawie paczki (kontrakty/kod) przeprowadz {n} lekcji audytowych: "
        "podatnosc -> mechanizm -> skutki -> poprawka -> test, ktory pada na podatnej wersji "
        'i przechodzi na poprawionej. meta.task_type = "audit".'
    ),
    "build_module": (
        "Na podstawie paczki zaprojektuj i napisz {n} kompletnych, wieloplikowych modulow "
        "(plan plikow i interfejsow, kod kazdego pliku, testy, instrukcja uruchomienia). "
        'meta.task_type = "build_module".'
    ),
    "crosschain": (
        "Na podstawie paczki zrob {n} lekcji o mostach/cross-chain: przeplyw lock-mint/burn-release, "
        "relayer, replay, finalizacja, wznowienie po bledzie. Pokaz test e2e na lokalnych anvil. "
        'meta.task_type = "crosschain".'
    ),
    "plain_commands": (
        "Wygeneruj {n} krotkich, realistycznych, NIECHLUJNYCH polecen uzytkownika po polsku "
        "(literowki, skroty, brak kontekstu, mieszanka PL/EN), a w odpowiedzi sekcja Zrozumienie "
        "jasno nazywa interpretacje i zalozenia; w co czwartej lekcji polecenie jest "
        'niejednoznaczne - wskaz dwie interpretacje, wybierz jedna. meta.task_type = "plain_commands".'
    ),
}

# Kolejnosc grup = priorytet. NAJPIERW rdzen krypto-kodu, NA KONCU frontendy
# portfeli (JS/TS/React - mniejsza wartosc dla "mistrza krypto-kodu").
GROUP_ORDER = [
    "bitcoin", "keys", "evm", "bridge", "bridge_code", "crosschain", "defi",
    "security", "zk", "chain", "l2", "exchange", "oracle", "aa",
    "gpu", "hwwallet", "math", "solana", "pybind", "other",
    "wallet", "wallet_code", "audit_notes", "scratch",
]
# Kolejnosc = waznosc repozytorium (0 = najwazniejsze).
REPO_PRIORITY = [
    "bitcoinjs__bitcoinjs-lib", "bitcoinjs__bip39", "bitcoinjs__bip32",
    "bitcoinjs__ecpair", "bitcoinjs__wif", "bitcoinjs__tiny-secp256k1",
    "paulmillr__noble-curves", "paulmillr__noble-hashes", "paulmillr__noble-secp256k1",
    "paulmillr__scure-bip32", "paulmillr__scure-bip39", "bitcoin__bips",
    "bitcoin-core__secp256k1", "trezor__python-mnemonic", "iancoleman__bip39",
    "rust-bitcoin__rust-bitcoin", "bitcoindevkit__bdk",
    "ethers-io__ethers.js", "wevm__viem", "ethereum__web3.py",
    "OpenZeppelin__openzeppelin-contracts", "foundry-rs__foundry",
    "foundry-rs__forge-std", "ethereum__solidity", "Vectorized__solady",
    "transmissions11__solmate", "PaulRBerg__prb-math", "Uniswap__v2-core",
    "Uniswap__v3-core", "ethereumjs__ethereumjs-monorepo",
    "ethereum__js-ethereum-cryptography", "indutny__elliptic",
    "ethereum__EIPs", "ethereum__consensus-specs", "ethereum__go-ethereum",
    "ccxt__ccxt", "lifinance__sdk", "coral-xyz__anchor",
    "OffchainLabs__nitro", "ethereum-optimism__optimism", "matter-labs__zksync-era",
]


def _iter_json_objects(s):
    """Wyciaga kolejne obiekty {...} z tekstu (odporne na pretty-print i { } w stringach)."""
    i, n = 0, len(s)
    while i < n:
        if s[i] == "{":
            depth, in_str, esc, j = 0, False, False, i
            while j < n:
                c = s[j]
                if in_str:
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == '"':
                        in_str = False
                else:
                    if c == '"':
                        in_str = True
                    elif c == "{":
                        depth += 1
                    elif c == "}":
                        depth -= 1
                        if depth == 0:
                            yield s[i:j + 1]
                            i = j
                            break
                j += 1
            else:
                break
        i += 1


def extract_lessons(content):
    """Parsuje odpowiedz nauczyciela niezaleznie od formatu (JSONL / tablica / pretty)."""
    txt = content.replace("```json", "").replace("```", "").strip()
    out = []
    for chunk in _iter_json_objects(txt):
        try:
            obj = json.loads(chunk, strict=False)  # strict=False toleruje surowe \n w stringach
        except json.JSONDecodeError:
            continue
        if isinstance(obj, list):
            for x in obj:
                if isinstance(x, dict) and "messages" in x:
                    out.append(x)
        elif isinstance(obj, dict) and "messages" in obj:
            out.append(obj)
    return out


def extract_lessons_delimited(content):
    """Parser formatu <<<LEKCJA>>>/<<<USER>>>/<<<ASSISTANT>>>/<<<KONIEC>>>.
    Tolerancyjny: model czesto POMIJA marker ASSISTANT - wtedy dzielimy blok
    po pierwszym naglowku szkiletu ('## Zrozumienie' itp.)."""
    out = []
    for block in re.split(r"<<<\s*LEKCJA\s*>>>", content, flags=re.IGNORECASE)[1:]:
        block = re.split(r"<<<\s*KONIEC\s*>>>", block, flags=re.IGNORECASE)[0]
        m = re.search(r"<<<\s*USER\s*>>>", block, re.IGNORECASE)
        if not m:
            continue
        rest = block[m.end():]
        a = re.search(r"<<<\s*(ASSISTANT|ASSISTENT|ODPOWIEDZ|ODPOWIED[ŹZ]|ASST)\s*>>>",
                      rest, re.IGNORECASE)
        if a:
            user, asst = rest[:a.start()].strip(), rest[a.end():].strip()
        else:
            h = re.search(r"^##\s*[A-Za-zĄĆĘŁŃÓŚŹŻ]", rest, re.MULTILINE)
            if not h:
                continue
            user, asst = rest[:h.start()].strip(), rest[h.start():].strip()
        if user and asst:
            out.append({
                "messages": [
                    {"role": "user", "content": user},
                    {"role": "assistant", "content": asst},
                ]
            })
    return out


def extract_lessons_any(content):
    """Najpierw format delimiterowy (odporny), potem JSON jako fallback."""
    lsn = extract_lessons_delimited(content)
    if lsn:
        return lsn
    return extract_lessons(content)


def build_caller(key, model, max_tokens, retries=4, timeout=900, reasoning=None):
    def call(system, user):
        payload = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if reasoning is not None:
            payload["reasoning"] = reasoning
        headers = {
            "Authorization": "Bearer %s" % key,
            "Content-Type": "application/json",
            "HTTP-Referer": "https://localhost/bielik-krypto",
            "X-Title": "bielik-krypto-lessons",
        }
        last = None
        for attempt in range(retries):
            try:
                r = requests.post(URL, headers=headers, data=json.dumps(payload), timeout=timeout)
                if r.status_code == 200:
                    return r.json()
                last = "HTTP %s: %s" % (r.status_code, r.text[:200])
            except Exception as e:  # noqa: BLE001
                last = "%s: %s" % (type(e).__name__, str(e)[:200])
            time.sleep(3 * (attempt + 1))
        print("  [blad API] %s" % last, flush=True)
        return None

    return call


def order_score(path):
    parts = Path(path).parts
    group = ""
    repo = ""
    for i, p in enumerate(parts):
        if p == "packets" and i + 1 < len(parts):
            group = parts[i + 1]
            repo = parts[i + 2] if i + 2 < len(parts) else ""
            break
    g = GROUP_ORDER.index(group) if group in GROUP_ORDER else 99
    r = REPO_PRIORITY.index(repo) if repo in REPO_PRIORITY else 999
    return (r, g, repo, str(path))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--packets", default="/opt/agent-finetune/packets")
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default=os.environ.get("ANTHROPIC_MODEL", "anthropic/claude-sonnet-5"))
    ap.add_argument("--task", default=None, help="konkretny typ; domyslnie rotacja")
    ap.add_argument("--per-packet", type=int, default=5)
    ap.add_argument("--max-lessons", type=int, default=0, help="0 = bez limitu")
    ap.add_argument("--limit", type=int, default=0, help="ile paczek przetworzyc (0 = wszystkie nowe)")
    ap.add_argument("--groups", default=None, help="lista grup po przecinku, np. bitcoin,evm")
    ap.add_argument("--max-tokens", type=int, default=16000)
    ap.add_argument("--sleep", type=float, default=1.0)
    ap.add_argument("--reasoning", default="off", choices=["off", "low", "medium", "high"])
    ap.add_argument("--skip-junk", action=argparse.BooleanOptionalAction, default=True,
                    help="pomijaj paczki bez realnego kodu (slowniki, same configi)")
    ap.add_argument("--exclude-solidity", action=argparse.BooleanOptionalAction, default=True,
                    help="pomijaj paczki Solidity (sa w datasetach: braindao/samscrack)")
    ap.add_argument("--min-code-signals", type=int, default=6)
    ap.add_argument("--style-examples", type=int, default=2,
                    help="ile wzorcowych lekcji (styl Sonnet-5) dolaczyc do promptu")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    key = os.environ.get("OPENROUTER_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
    if not key and not args.dry_run:
        sys.exit("Brak OPENROUTER_API_KEY / ANTHROPIC_AUTH_TOKEN.")

    reasoning = {
        "off": {"enabled": False},
        "low": {"effort": "low"},
        "medium": {"effort": "medium"},
        "high": {"effort": "high"},
    }.get(args.reasoning, None)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done_file = out_path.with_suffix(out_path.suffix + ".done")
    done = set(done_file.read_text(encoding="utf-8").split("\n")) if done_file.exists() else set()

    packets = sorted(Path(args.packets).rglob("packet_*.txt"), key=order_score)
    if args.groups:
        gs = {g.strip() for g in args.groups.split(",")}
        packets = [p for p in packets if any(("/%s/" % g) in str(p).replace("\\", "/") for g in gs)]

    style = style_block(load_style_examples(args.style_examples))
    if style:
        print("[styl] wzorcowe lekcje: %d (%.1f kB promptu)" % (args.style_examples, len(style) / 1024))
    sys_prompt = SYSTEM_PROMPT + style
    call = build_caller(key, args.model, args.max_tokens, reasoning=reasoning)
    tasks = list(TASKS)
    made_total = 0
    done_pkts = 0
    skipped = 0
    used = {"in": 0, "out": 0, "calls": 0}

    for pkt in packets:
        if str(pkt) in done:
            continue
        if args.limit and done_pkts >= args.limit:
            break
        if args.max_lessons and made_total >= args.max_lessons:
            break

        text = pkt.read_text(encoding="utf-8", errors="replace")
        header = text.split("\n", 2)[0].replace("### PACZKA: ", "").strip()

        # --- FILTR WARTOSCI: tylko realny kod, bez tego co juz jest w datasetach ---
        if args.skip_junk and looks_junk(text, args.min_code_signals):
            skipped += 1
            with open(done_file, "a", encoding="utf-8") as f:
                f.write(str(pkt) + "\n")
            continue
        if args.exclude_solidity and is_mostly_solidity(text):
            skipped += 1
            with open(done_file, "a", encoding="utf-8") as f:
                f.write(str(pkt) + "\n")
            continue

        task = args.task or pick_task(text, done_pkts)
        user = (
            TASKS[task].format(n=args.per_packet)
            + "\n\nWypisz lekcje wylacznie w formacie z delimiterami "
              "<<<LEKCJA>>> / <<<USER>>> / <<<ASSISTANT>>> / <<<KONIEC>>>. Zero JSON.\n\n"
            + text
        )

        if args.dry_run:
            print("[dry] %s | task=%s | %d B" % (pkt, task, len(text)), flush=True)
            done_pkts += 1
            made_total += args.per_packet
            continue

        t0 = time.time()
        resp = call(sys_prompt, user)
        if not resp:
            continue
        ch = (resp.get("choices") or [{}])[0]
        msg = ch.get("message") or {}
        content = msg.get("content") or ""
        u = resp.get("usage") or {}
        used["in"] += u.get("prompt_tokens", 0)
        used["out"] += u.get("completion_tokens", 0)
        used["calls"] += 1
        if not content.strip():
            print("  [uwaga] pusta tresc (%s) - zwieksz --max-tokens lub reasoning=off"
                  % ch.get("finish_reason"), flush=True)
            continue

        ok = 0
        lessons = extract_lessons_any(content)
        with open(out_path, "a", encoding="utf-8") as f:
            for obj in lessons:
                msgs = obj.get("messages")
                if not (isinstance(msgs, list) and len(msgs) >= 2):
                    continue
                if is_meta_or_refusal(msgs[1].get("content", "")):
                    continue  # meta-wyjasnienie/odmowa nauczyciela -> NIE ucz tego
                obj.setdefault("meta", {})
                obj["meta"].setdefault("source", header)
                obj["meta"]["teacher"] = args.model
                obj["meta"].setdefault("task_type", task)
                f.write(json.dumps(obj, ensure_ascii=False) + "\n")
                ok += 1
        if ok == 0:
            raw_path = out_path.with_suffix(".raw_%d.txt" % done_pkts)
            raw_path.write_text(content, encoding="utf-8")
            print("  [uwaga] 0 lekcji (finish=%s, reasoning=%s) - surowe: %s"
                  % (ch.get("finish_reason"), bool(msg.get("reasoning")), raw_path), flush=True)

        made_total += ok
        done_pkts += 1
        with open(done_file, "a", encoding="utf-8") as f:
            f.write(str(pkt) + "\n")
        print("[%d] %s | %s | +%d lekcji | %.0fs | razem=%d | tok in/out=%d/%d"
              % (done_pkts, task, header, ok, time.time() - t0, made_total,
                 used["in"], used["out"]), flush=True)
        time.sleep(args.sleep)

    print("\n=== PODSUMOWANIE ===")
    print("paczki: %d | lekcje: %d | pominiete(junk/solidity): %d | API calls: %d"
          % (done_pkts, made_total, skipped, used["calls"]))
    print("tokeny: in=%d out=%d" % (used["in"], used["out"]))
    print("zapisano do: %s" % out_path)


if __name__ == "__main__":
    main()

