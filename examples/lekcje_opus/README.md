# Lekcje Claude Opus — wzorzec dla własnych danych

Prawdziwe lekcje napisane przez **Claude Opus** (nauczyciel), w formacie
**sesji agenta Cline** — z wywołaniami narzędzi, nie tylko pytanie→odpowiedź.
Wrzucone jako **wzorzec**, żebyś mógł zobaczyć, jak wyglądają dobre dane SFT
dla modelu agentowego i zrobić własne w tym stylu.

> Kontekst: [PRZYKLAD_ZLEJ_I_DOBREJ.md](../PRZYKLAD_ZLEJ_I_DOBREJ.md) wyjaśnia
> **dlaczego** tak, ten katalog pokazuje **jak** to wygląda w praktyce.

**218 lekcji** w 55 plikach. Wszystkie przeszły `validate_data.py`
(szkielet 5 sekcji, brak sekretów, brak odmów, `node --check`).

---

## Struktura

```
*.jsonl            31 plików - lekcje w 3 wariantach formatu
*.txt               7 plików - te same lekcje w formacie surowym
                   (<<<LEKCJA>>> ... <<<KONIEC>>>, czytelne dla człowieka)
plan/*.jsonl       19 plików - warianty w trybie PLAN (model planuje,
                   nie wykonuje)
narzedzia/          5 plików - definicje narzędzi Cline + konwertery
```

### Trzy warianty formatu (ten sam materiał)

| wariant | plik | po co |
|---|---|---|
| `native` | `opus_agent_XX_native.jsonl` | **pełna sesja Cline**: `user → assistant → tool → assistant → tool → …` z prawdziwymi wywołaniami i wynikami. Najbardziej wartościowy. |
| `canonical` | `opus_agent_XX_canonical.jsonl` | ta sama treść spłaszczona do `user/assistant` — dla modeli bez obsługi narzędzi |
| `cline` | `opus_agent_XX_cline.jsonl` | wariant z tool-callami w formacie Cline |

### Przykład lekcji `native`

```json
{
  "messages": [
    {"role": "user",      "content": "<user_input mode=\"act\">…</user_input>"},
    {"role": "assistant", "content": "…", "tool_calls": [...]},
    {"role": "tool",      "content": "[{…prawdziwy wynik…}]"},
    {"role": "assistant", "content": "…", "tool_calls": [...]},
    {"role": "assistant", "content": "…finalna odpowiedź…"}
  ],
  "tools": [...],              // schematy narzędzi (wspólne dla całego zbioru)
  "meta": {
    "id": "agent_ripemd160_openssl3",
    "topic": "honesty+debug",
    "env": "Ubuntu 22.04, Python 3.10.12, OpenSSL 3.0.2",
    "verified": "outputs recorded live",
    "format": "native"
  }
}
```

Zwróć uwagę na `"verified": "outputs recorded live"` — **wyniki narzędzi są
prawdziwe**, nie wymyślone. To jest różnica między danymi, które uczą agenta
pracy, a danymi, które uczą go *udawania* pracy.

---

## Tematyka

Lekcje pokrywają biblioteki, na których opiera się praca z krypto:

| obszar | biblioteki / tematy |
|---|---|
| Bitcoin | `bitcoinjs-lib`, PSBT, BIP32/39/49/84/86, taproot, timelocki, fee/vsize |
| Bitcoin (protokół) | BIP-32/39/68/141/143/174/340/341/342 |
| EVM | `ethers` v6, `viem`, EIP-1559, EIP-712, typed data, dekodowanie revertów |
| Kryptografia | `@noble/curves`, `@noble/hashes`, `scure-bip32/39`, secp256k1, schnorr, ed25519 |
| Solidity | OpenZeppelin, solady, Uniswap v2/v3 |
| Giełdy / mosty | `ccxt`, LI.FI SDK |

**Najwięcej dają lekcje typu `fix_bug`** — błąd w pytaniu, diagnoza i poprawka
z wyjaśnieniem „dlaczego". Uczą diagnozy, a nie przepisywania przykładów z docs.

### Tematy lekcji agentowych (`opus_agent_*`)

Pokazują zachowania agenta, których nie da się nauczyć samym kodem:

- **honesty** — „nie wiem, sprawdź" zamiast zgadywania (`agent_ripemd160_openssl3`)
- **debug** — objaw → hipoteza → test → poprawka
- **sprawdzanie narzędziem** — `which`/`du`/`df` zamiast zakładania
- **radzenie sobie z błędami API** — GitHub `401`/`403`/rate limit,
  `AuthenticationError` z giełdy, różnice ECDH między bibliotekami

---

## `narzedzia/`

| plik | co to |
|---|---|
| `cline_tools.json` | schematy 5 narzędzi Cline (read_files, run_commands, fetch_web_content, editor, ask_question) |
| `cline_system_prompt.tpl` | prompt systemowy Cline (z placeholderami `{platform}`, `{date}`, `{cwd}`) |
| `agentfmt.py`, `agentfmt2.py` | konwertery sesji → format treningowy |
| `render_bielik.py` | renderowanie lekcji pod Bielika (bez narzędzi) |

Te same pliki są używane przez `scripts/build_qwen_dataset.py`, więc format
danych treningowych jest spójny z tymi przykładami.

---

## Sanityzacja

Ten katalog **przed publikacją** został przeszukany i oczyszczony:

| sprawdzone | wynik |
|---|---|
| prywatne ścieżki (`/home/<user>`, `/mnt/d/...`, `C:\Users`) | usunięte → `/home/dev` |
| publiczne IP autora | zamienione → `203.0.113.10` (RFC 5737, zakres dokumentacyjny) |
| klucze API / tokeny | brak prawdziwych — tylko placeholdery (`'test'`, `process.env.*`) |
| klucze prywatne (hex 64) | **wyłącznie publiczne wektory testowe** (BIP340, punkt G, klucz `0x03`) |
| mnemonic | **kanoniczny wektor testowy BIP39** (`abandon … about`) |
| e-maile | tylko `*@example.com` (RFC 2606) |

Jeśli publikujesz własne lekcje — przejdź [`SANITIZE_CHECKLIST.md`](../../SANITIZE_CHECKLIST.md)
i użyj [`scripts/validate_data.py`](../../scripts/validate_data.py).

---

## Pochodzenie i licencja

Lekcje napisane przez autora projektu z użyciem **Claude Opus** jako nauczyciela.
Wyniki narzędzi pochodzą z prawdziwych uruchomień na publicznych bibliotekach
(bitcoinjs-lib, viem, noble, scure, OpenZeppelin, ccxt — linki w
[DATA_SOURCES.md](../../DATA_SOURCES.md)).

**Kod w lekcjach:** fragmenty bibliotek open source — zachowaj ich licencje.
**Lekcje:** udostępnione jako wzorzec do nauki; sprawdź
[NOTICE.md](../../NOTICE.md) przed użyciem komercyjnym.
