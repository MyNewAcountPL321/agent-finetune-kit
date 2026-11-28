# Lekcje DeepSeek — „paczki" z prawdziwych repozytoriów

Lekcje wygenerowane przez **DeepSeek v4.1 Flash** (nauczyciel) z **prawdziwych
plików dokumentacji** publicznych bibliotek krypto. Każda lekcja mówi wprost,
z którego pliku i commita powstała.

**495 lekcji** w 4 plikach (+ 80 lekcji z konwersji publicznych datasetów HF).
Wrzucone jako wzorzec, żebyś mógł zobaczyć, jak wyglądają dane SFT
**zakotwiczone w prawdziwym źródle**.

---

## Struktura

| plik | lekcji | źródło (`meta.source`) |
|---|---|---|
| `packets_bitcoin.jsonl` | 120 | `bitcoinjs/bitcoinjs-lib` — CHANGELOG, README |
| `packets_bridge.jsonl` | 126 | `ccxt/ccxt`, LI.FI SDK — mosty, DeFi |
| `packets_evm.jsonl` | 124 | `ethers-io/ethers.js`, `wevm/viem` — EIP-7702, EIP-1559 |
| `packets_wallet.jsonl` | 125 | `coral-xyz/anchor`, `AmbireTech/ambire-common`, `ACINQ/phoenix` |
| `z_hf_audyt_cot.jsonl` | 40 | `samscrack/solidity-audit-cot` (konwersja z HF) |
| `z_hf_solidity.jsonl` | 40 | `braindao/solidity-base-sft-300k-v1` (konwersja z HF) |

> Pakiety `006_packets_*` w oryginale zawierały lekcje od **dwóch** nauczycieli
> (DeepSeek + Claude Sonnet). Tutaj zostawiłem **tylko DeepSeeka** — dlatego
> 120 z 146, a nie 146.

---

## Format lekcji

```json
{
  "messages": [
    {"role": "user", "content": "…polecenie po polsku…"},
    {"role": "assistant", "content": "## Zrozumienie\n…\n## Plan\n…\n## Rozwiązanie\n…\n## Weryfikacja\n…\n## Pułapki\n…"}
  ],
  "meta": {
    "topic": "bitcoin-tx-values-bigint-migration",
    "task_type": "api_usage",
    "lang": "pl",
    "difficulty": 2,
    "source": "bitcoinjs/bitcoinjs-lib@213563ff6b6ee363541449ebc0f6927d4d556921:CHANGELOG.md",
    "teacher": "deepseek/deepseek-v4.1-flash"
  }
}
```

### Kluczowe pole: `source` z **commitem**

```
bitcoinjs/bitcoinjs-lib@213563ff6b6ee363541449ebc0f6927d4d556921:CHANGELOG.md
                        └── pełny SHA ──┘                    └── plik ──┘
```

Dzięki temu **wiesz dokładnie, z której wersji dokumentacji** powstała lekcja —
i możesz ją zweryfikować. To rozwiązuje problem „API zmieniło się od czasu
treningu": widzisz, na jakim commicie dane powstały.

### Pola `meta`

| pole | znaczenie |
|---|---|
| `task_type` | `api_usage`, `build_module`, `fix_bug`, `audit` |
| `lang` | `pl` (te pakiety) lub `en` |
| `difficulty` | 1–4 |
| `source` | repo + commit + plik, z którego nauczyciel czytał |
| `teacher` | który model wygenerował lekcję |

---

## Jak te lekcje powstały

```
1. Pobranie repo biblioteki na konkretnym commicie
        ↓
2. Podział dokumentacji na "paczki" (packets) — po ~1 temat
        ↓
3. Nauczyciel (DeepSeek) czyta paczkę → pisze lekcję w formacie 5 sekcji
        ↓
4. Filtr automatyczny (validate_data.py) — 9 kryteriów jakości
        ↓
5. exec_filter.py — kod z lekcji jest NAPRAWDĘ uruchamiany
```

Kroki 4–5 są istotne: lekcja, której kod nie działa, **nie wchodzi** do zbioru.
Dlatego `## Weryfikacja` w tych lekcjach zawiera prawdziwe wyniki.

Skrypty: [`gen_lessons_from_packets.py`](../../scripts/gen_lessons_from_packets.py),
[`make_packets.py`](../../scripts/make_packets.py),
[`exec_filter.py`](../../scripts/exec_filter.py).

---

## Dlaczego lekcje z „paczek" są dobre

| zaleta | dlaczego to ważne |
|---|---|
| **zakotwiczone w źródle** | nauczyciel czyta docs, nie zmyśla z pamięci |
| **commit w metadanych** | wiesz, na jakiej wersji API lekcja powstała |
| **wymuszony szkielet 5 sekcji** | odpowiedź pokazuje proces, nie tylko kod |
| **kod uruchamiany** | „## Weryfikacja" zawiera prawdziwy wynik, nie obietnicę |
| **po polsku** | uczy odpowiadać w PL, nie tylko rozumieć |

Ograniczenie: **jeden nauczyciel = jedno spojrzenie**. Dlatego w projekcie
dane pochodzą od kilku nauczycieli (DeepSeek, Sonnet, Opus + prawdziwe sesje
Cline) — różnorodność chroni przed nauczeniem się stylu jednego modelu.

---

## Sanityzacja

Ten katalog **przed publikacją** został przeszukany:

| sprawdzone | wynik |
|---|---|
| prywatne ścieżki (`/home/<user>`, `/mnt/d/...`, `C:\Users`) | 0 trafień |
| klucze API / tokeny / `password=` | 0 trafień |
| e-maile | tylko `*@example.com` (RFC 2606) |
| IP | tylko zakresy dokumentacyjne/lokalne |

---

## Pochodzenie i licencja

Lekcje: **DeepSeek v4.1 Flash** na podstawie publicznej dokumentacji.
Kod i dokumentacja źródłowa należą do swoich projektów — linki i licencje
w [DATA_SOURCES.md](../../DATA_SOURCES.md).

Próbki `z_hf_*` pochodzą z publicznych datasetów
(`samscrack/solidity-audit-cot`, `braindao/solidity-base-sft-300k-v1`) —
sprawdź ich karty przed użyciem komercyjnym. Szczegóły: [NOTICE.md](../../NOTICE.md).
