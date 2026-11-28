# ✅ SANITIZE CHECKLIST — przeczytaj PRZED `git push`

Twoje sesje Cline i lekcje zawierają **prawdziwą pracę**: ścieżki, nazwy projektów,
kod, czasem dane wrażliwe. Publiczne repo z tym = wyciek. Przejdź tę listę.

---

## 1. Czego NIGDY nie commituj

- [ ] `dataset_cline/`, `dataset_qwen/`, `dataset_wartosciowy/`, `data/`, `packets/`, `raw/`
- [ ] `models/`, `*.safetensors`, `*.gguf`, `*.bin`
- [ ] `runs/` (checkpointy)
- [ ] `.env`, klucze API, tokeny HF
- [ ] `*.rar`, `*.zip` (archiwa z danymi)

→ `.gitignore` w tym repo to już blokuje. **Sprawdź, że działa:**
```bash
git status --short | head -30      # nie może pokazywać danych/wag
git check-ignore -v dataset_cline/cline_lessons.jsonl
```

---

## 2. Prywatne ścieżki i nazwy — do zamiany

W skryptach i dokumentach podmieniono już automatycznie:

| Było (prywatne) | Jest (neutralne) |
|---|---|
| `/mnt/d/agent-finetune` | `/opt/agent-finetune` |
| `/home/user` | `/home/user` |
| `C:\Users\user\...` | `/home/user/...` |
| `user`, `user` | `user` |

**Sprawdź, czy nic nie zostało:**
```bash
grep -rniE 'user|user|agent-finetune|C:\\\\Users' github_repo/ --include='*' | head -20
```
Zero wyników = OK.

---

## 3. Sekrety w danych i kodzie

- [ ] Przeskanuj lekcje/sesje pod kątem kluczy (masz to w `refusal_filter.py` +
      `validate_data.py` → `find_secret`):
```bash
grep -rniE 'sk-ant-|sk-[A-Za-z0-9]{32}|AKIA[0-9A-Z]{16}|ghp_|hf_|xprv|[5KL][1-9A-HJ-NP-Za-km-z]{50}' \
  github_repo/ | head
```
- [ ] Klucze prywatne / mnemoniki / seedy — **nigdy** w danych treningowych ani w repo.
- [ ] Tokeny i hasła w przykładach → zamień na `sk-EXAMPLE`, `hf_EXAMPLE`.

---

## 4. Nazwy projektów i domen w sesjach

Sesje agenta zawierają nazwy Twoich projektów, domen, adresów IP, ścieżek.
Jeśli publikujesz **jakiekolwiek** fragmenty sesji jako przykłady:

- [ ] Zamień nazwy projektów na `projekt-a`, `projekt-b`
- [ ] Zamień IP/domeny na `example.com`, `192.0.2.1`
- [ ] Usuń fragmenty kodu, które nie są open source
- [ ] Usuń ścieżki do prywatnych katalogów

---

## 5. Licencje danych

- [ ] Repozytoria kodu — sprawdź licencje (MIT/Apache OK, GPL ma ograniczenia)
- [ ] Słowniki (Tatoeba CC-BY, Wiktionary CC-BY-SA, FreeDict GPL) — **wymień źródła**
- [ ] Datasety HF — sprawdź `license` w karcie modelu
- [ ] W README podaj atrybucję i linki do źródeł

---

## 6. Przed pierwszym push

```bash
cd github_repo
git init
git add .
git status --short          # PRZEJRZYJ RĘCZNIE każdą pozycję
du -sh .git 2>/dev/null
git commit -m "Initial commit"
```

**Ostatnia kontrola rozmiaru** — repo nie powinno być ciężkie:
```bash
du -sh github_repo --exclude=.git
```
Jeśli > 50 MB, prawdopodobnie wkradły się dane.

---

## 7. Dodatkowo: historia sesji

Jeśli kiedykolwiek commitowałeś dane/klucze i je usunąłeś — **zostają w historii git**.
Wtedy: `git filter-repo` albo usuń repo i utwórz na nowo.

---

## 8. Automat: `check_no_leaks.sh` + hook pre-commit

Zamiast sprawdzać ręcznie — zainstaluj hook, który **zablokuje commit** z
prywatnymi danymi:

```bash
bash scripts/install_hooks.sh          # jednorazowo po klonie
```

Od tej pory każdy `git commit` uruchamia `scripts/check_no_leaks.sh --staged`.

Skaner wykrywa:

| co | przykład |
|---|---|
| ścieżki do venv konkretnego użytkownika | `/home/<user>/ai/venv` |
| adresy IP (poza localhost i RFC 5737/1918) | `203.0.113.10` to zakres dokumentacyjny — nie jest flagowany |
| tokeny | `ghp_…`, `github_pat_…`, `sk-ant-…`, `sk-proj-…`, `AKIA…` |
| klucze prywatne | `-----BEGIN … PRIVATE KEY-----` |
| **Twoje własne wzorce** | z `leak_patterns.txt` (gitignored) |

```bash
cp leak_patterns.example.txt leak_patterns.txt   # wpisz swoje sciezki/login
$EDITOR leak_patterns.txt
bash scripts/check_no_leaks.sh                   # skan całego repo
```

**Uwaga na false positives:** nie wpisuj krótkich fragmentów słów. `opini`
pasuje do polskiego „opinia", `bron` do „zabroniony". Skrypt celowo **nie**
flaguje `/home/user/ai/venv` ani `127.0.0.1`/`192.0.2.1`/`203.0.113.x`
(generyczne placeholdery i zakresy dokumentacyjne).

> ⚠️ **Force push nie wystarczy.** GitHub trzyma stare obiekty po przepisaniu
> historii — można je pobrać, znając SHA. Jeśli wyciekły prawdziwe sekrety:
> **usuń repo i utwórz na nowo**. Unieważnienie tokenu/klucza jest ważniejsze
> niż czyszczenie historii.
