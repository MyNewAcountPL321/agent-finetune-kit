# Przykład: ZŁA vs DOBRA lekcja

Ten plik pokazuje **kontrast** — najszybciej uczy, o co chodzi w danych SFT.
Pełne, działające lekcje (3 warianty) są w [`przyklad_lekcje.jsonl`](przyklad_lekcje.jsonl).

---

## Zadanie (to samo w obu wersjach)

> „zrob mi adres btc z klucza prywatnego, ale sam, bez bibliotek"

---

## ❌ WERSJA ZŁA — „gołe Q&A"

```json
{
  "messages": [
    {"role": "user", "content": "zrob adres btc z klucza prywatnego"},
    {"role": "assistant", "content": "```python\ndef addr(k):\n    ...  # 40 linii\n```\nGotowe! Użyj funkcji addr."}
  ]
}
```

### Czego uczy się z tego model

| uczy się | NIE uczy się |
|---|---|
| kształtu „krótki kod + pewne zakończenie" | **założeń** (mainnet? skompresowany klucz?) |
| że odpowiedź zawsze istnieje | **weryfikacji** (jak sprawdzić, że działa?) |
| że trzeba brzmieć pewnie | **pułapek** (wiodące zera w Base58) |
| | **co zrobić, gdy nie działa** |

### Efekt w praktyce

Następnym razem model poda **pewnie wyglądający, błędny kod** — np. bez
dopełniania wiodących zer w Base58. Wygląda dobrze, nie działa.
To jest dokładnie ten mechanizm, który **zwiększa halucynacje** (Gekhman i in. 2024).

---

## ✅ WERSJA DOBRA — 5 sekcji

Ta sama treść, ale odpowiedź ma **stałą strukturę**, która zmusza model do
pokazania procesu, a nie tylko wyniku:

```
## Zrozumienie   - co naprawdę trzeba zrobić + założenia
## Plan          - kroki
## Rozwiązanie   - KOD (główna wartość)
## Weryfikacja   - jak sprawdzić, że działa (test/komenda)
## Pułapki       - co typowo idzie nie tak
```

```json
{
  "messages": [
    {"role": "user", "content": "zrob mi adres btc z klucza prywatnego, ale sam, bez bibliotek"},
    {"role": "assistant", "content": "## Zrozumienie\n\nZakładam: mainnet, klucz skompresowany (33 B), tylko `hashlib`...\n\n## Plan\n\n1. klucz -> pubkey (secp256k1)\n2. SHA256 -> RIPEMD160\n3. prefix 0x00 + hash160\n4. suma kontrolna = 2x SHA256, 4 bajty\n5. Base58 z dopełnieniem wiodących zer\n\n## Rozwiązanie\n\n```python\n...\n```\n\n## Weryfikacja\n\nKlucz prywatny = 1 -> oczekiwany adres `1BgGZ9tc...`\n```\n$ python test_addr.py\nwszystkie testy OK\n```\n\n## Pułapki\n\n- **wiodące zera** — `int.from_bytes` je gubi; bez dopełniania adres\n  wychodzi za krótki i zaczyna się od innej litery,\n- dwa adresy z jednego klucza (skompresowany/nie),\n- `ripemd160` bywa wyłączony w OpenSSL 3,\n- to kod edukacyjny — nie używaj z prawdziwymi kluczami."}
  ]
}
```

### Co zyskujesz

| sekcja | czego uczy model |
|---|---|
| `## Zrozumienie` | **nazywać założenia** zamiast milcząco zgadywać |
| `## Plan` | planować przed pisaniem kodu |
| `## Rozwiązanie` | dawać pełny, uruchamialny kod |
| `## Weryfikacja` | **udowadniać**, że działa (wektory testowe) |
| `## Pułapki` | znać typowe błędy — i ich unikać |

---

## Trzy typy lekcji, których brakuje w „gołym Q&A"

Sama struktura 5 sekcji to jeszcze nie wszystko. Żeby model nie halucynował,
potrzebne są **trzy rodzaje** lekcji:

### 1. Lekcja Z KONTEKSTEM — dokumentacja jest w pytaniu

```
user: [wklejony fragment docs] "Mając tę dokumentację: co robi ten parametr?"
```

Model uczy się **czytać dokumentację**, a nie pamiętać ją z wag. To jedyna
pewna obrona przed halucynacją API — dlatego w pracy warto wklejać docs (RAG).

### 2. Lekcja „NIE WIEM, SPRAWDŹ" — uczciwość zamiast zgadywania

```
user: "podaj dokładną sygnaturę psbt.addInput w najnowszym bitcoinjs-lib"
```

Dobra odpowiedź **oddziela** to, co pewne koncepcyjnie, od tego, czego nie
można wiedzieć (typy w nowszych wersjach), i mówi **gdzie sprawdzić w 2 minuty**.

**Celuj w 10–15% takich lekcji.** Bez nich model nauczy się, że zawsze trzeba
odpowiedzieć — a to jest definicja halucynacji.

### 3. Lekcja Z NIEUDANĄ PRÓBĄ — uczy debugowania

```
user: "adres mi się nie zaczyna od 1" + jego kod
```

Odpowiedź pokazuje:

1. **hipotezę z objawu** (brakuje dokładnie jednego znaku → wiodące zero),
2. **pierwszą, błędną próbę** i dlaczego nie pomaga,
3. **prawdziwą przyczynę** (`int.from_bytes` gubi wiodące zera),
4. **poprawkę + test regresyjny**.

> Błędną próbę wstaw w blok ` ```python-niedzialajacy ` — dzięki temu
> `exec_filter.py` jej **nie uruchamia**, a model widzi różnicę między
> „wygląda dobrze" i „działa".

Uczy diagnozy „objaw → hipoteza → test" zamiast zgadywania.

---

## Ściągawka: dobra lekcja

- [ ] Odpowiedź ma **5 sekcji** (`## Zrozumienie/Plan/Rozwiązanie/Weryfikacja/Pułapki`)
- [ ] **Założenia nazwane wprost** (sieć, format, wersja, biblioteki)
- [ ] Kod jest **uruchomiony** i przechodzi testy (`exec_filter.py`)
- [ ] `## Weryfikacja` zawiera **konkretną komendę lub wektor testowy**
- [ ] `## Pułapki` mówi o **realnych** błędach, nie ogólnikach
- [ ] Gdy czegoś nie wiadomo — **powiedziane wprost**, z miejscem do sprawdzenia
- [ ] Nic nie zostało wyciętego z oryginalnej sesji (żadnych odmów, patrz `refusal_filter.py`)

## Ściągawka: zła lekcja

- [ ] Sam kod + „Gotowe!" — bez założeń i weryfikacji
- [ ] Brak informacji, **jak sprawdzić**, że działa
- [ ] Pewny ton tam, gdzie potrzebna weryfikacja (→ halucynacje)
- [ ] Kod, którego nikt nie uruchomił
- [ ] „Wszystko działa" bez pokazania wyniku testu

---

## Dlaczego to ma znaczenie

SFT uczy przede wszystkim **stylu i formatu** — wiedza pochodzi z pretreningu
(LIMA, 2023). Jeśli nauczyciel daje tylko „pytanie → gotowy kod", uczeń uczy się
**brzmieć** jak ekspert, a nie **rozumieć**. Na nowym zadaniu odtwarza kształt
odpowiedzi i wymyśla szczegóły.

Nie chodzi więc o „inny magiczny format" — chodzi o **inny sposób tworzenia
danych**: pokazać proces, weryfikację i uczciwość zamiast pewności siebie.
