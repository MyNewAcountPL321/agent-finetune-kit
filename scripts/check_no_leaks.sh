#!/usr/bin/env bash
# =============================================================================
#  check_no_leaks.sh -- blokuje commit, jesli w plikach sa prywatne dane.
#
#  Po co: raz wypchnieta sciezka zostaje w historii gita NA ZAWSZE (git log -p
#  ja pokaze), a po force push GitHub i tak trzyma stary obiekt przez jakis czas.
#  Latwiej zapobiec niz czyscic.
#
#  Uzycie:
#    bash scripts/check_no_leaks.sh              # skan calego repo
#    bash scripts/check_no_leaks.sh --staged     # tylko pliki w git add (hook)
#
#  Wlasne wzorce (prywatne, NIE commitowane):
#    cp leak_patterns.example.txt leak_patterns.txt
#    $EDITOR leak_patterns.txt
#    (leak_patterns.txt jest w .gitignore)
#
#  Kod wyjscia: 0 = czysto, 1 = znaleziono wyciek.
# =============================================================================
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PATTERNS_FILE="$ROOT/leak_patterns.txt"
[ -f "$PATTERNS_FILE" ] || PATTERNS_FILE="$ROOT/leak_patterns.example.txt"

# --- wzorce UNIWERSALNE (dzialaja dla kazdego) ---
# Uwaga: NIE ma tu 'opini' (polskie "opinia") ani 'bron' ("zabroniony") -
# takie krotkie fragmenty slow dawaly false positives.
BUILTIN=(
  '/home/[a-z0-9_-]+/ai/venv'          # sciezka do venv konkretnego usera
  '[0-9]{1,3}(\.[0-9]{1,3}){3}'        # IP (sprawdzamy dalej, dozwolone zakresy)
  'ghp_[A-Za-z0-9]{20,}'               # klasyczny token GitHub
  'github_pat_[A-Za-z0-9_]{20,}'       # fine-grained token GitHub
  'sk-ant-[A-Za-z0-9_-]{20,}'          # klucz Anthropic
  'sk-proj-[A-Za-z0-9_-]{20,}'         # klucz OpenAI
  'AKIA[0-9A-Z]{16}'                   # klucz AWS
  'BEGIN [A-Z ]*PRIVATE KEY'           # klucz prywatny
)

# IP dozwolone (nie zglaszamy): localhost, zakresy dokumentacyjne RFC 5737,
# zakresy prywatne RFC 1918.
ALLOWED_IP='^(127\.0\.0\.1|0\.0\.0\.0|192\.0\.2\.|198\.51\.100\.|203\.0\.113\.|10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.)'

# Nazwy uzytkownikow, ktore sa GENERYCZNYMI placeholderami w dokumentacji
# (nie sa niczyim prywatnym loginem).
ALLOWED_USER='^/home/(user|dev|username|youruser|yourname|example|test)/'

if [ "${1:-}" = "--staged" ]; then
  FILES=$(git diff --cached --name-only --diff-filter=ACM 2>/dev/null)
else
  FILES=$(git ls-files 2>/dev/null)
fi

[ -z "$FILES" ] && { echo "check_no_leaks: brak plikow do sprawdzenia"; exit 0; }

# --- 1. wzorce uniwersalne ---
FAIL=0
for rx in "${BUILTIN[@]}"; do
  HITS=$(echo "$FILES" | while read -r f; do
    [ -f "$f" ] || continue
    grep -InE "$rx" "$f" 2>/dev/null
  done)
  [ -z "$HITS" ] && continue

  # dla sciezek /home/<user>/ai/venv odfiltruj generyczne placeholdery
  if [[ "$rx" == '/home/'* ]]; then
    HITS=$(echo "$HITS" | while IFS= read -r line; do
      P=$(echo "$line" | grep -oE '/home/[a-z0-9_-]+/ai/venv' | head -1)
      if [ -n "$P" ]; then
        echo "$P" | grep -qE "$ALLOWED_USER" || echo "$line"
      fi
    done)
    [ -z "$HITS" ] && continue
  fi

  # dla IP odfiltruj dozwolone zakresy (wyciagnij IP z linii i sprawdz kazde)
  if [[ "$rx" == '[0-9]{1,3}'* ]]; then
    HITS=$(echo "$HITS" | while IFS= read -r line; do
      BAD=$(echo "$line" | grep -oE '([0-9]{1,3}\.){3}[0-9]{1,3}' | grep -vE "$ALLOWED_IP")
      [ -n "$BAD" ] && echo "$line"
    done)
    [ -z "$HITS" ] && continue
  fi

  echo "WYCIEK: wzorzec '$rx'"
  echo "$HITS" | head -5 | sed 's/^/    /'
  [ "$(echo "$HITS" | wc -l)" -gt 5 ] && echo "    ... i wiecej"
  FAIL=1
done

# --- 2. nazwa TEGO komputera (hostname) ---
# Generyczne wzorce jej nie znaja, wiec czytamy ja lokalnie. Wykrywa np.
# wyciek nazwy maszyny w przykladach lub logach.
LOCAL_HOST="$(hostname 2>/dev/null | cut -d. -f1 || true)"
if [ -n "$LOCAL_HOST" ] && [ "$LOCAL_HOST" != "localhost" ] && [ ${#LOCAL_HOST} -ge 4 ]; then
  HITS=$(echo "$FILES" | while read -r f; do
    [ -f "$f" ] || continue
    grep -InF "$LOCAL_HOST" "$f" 2>/dev/null
  done)
  if [ -n "$HITS" ]; then
    echo "WYCIEK: nazwa tego komputera ('$LOCAL_HOST')"
    echo "$HITS" | head -5 | sed 's/^/    /'
    FAIL=1
  fi
fi

# --- 3. wlasne wzorce uzytkownika ---
if [ -f "$PATTERNS_FILE" ]; then
  while IFS= read -r pat; do
    case "$pat" in ''|'#'*) continue ;; esac
    HITS=$(echo "$FILES" | while read -r f; do
      [ -f "$f" ] || continue
      grep -InF "$pat" "$f" 2>/dev/null
    done)
    [ -z "$HITS" ] && continue
    echo "WYCIEK: wzorzec wlasny '$pat'"
    echo "$HITS" | head -5 | sed 's/^/    /'
    FAIL=1
  done < "$PATTERNS_FILE"
fi

if [ "$FAIL" = "0" ]; then
  echo "check_no_leaks: CZYSTO (sprawdzono $(echo "$FILES" | wc -l) plikow)"
  exit 0
fi

echo
echo "BLAD: powyzej sa prywatne dane. Popraw je przed commitem."
echo "Jesli to false positive - dodaj wzorzec do wyjatkow lub popraw skrypt."
echo "Wzorce wlasne: $PATTERNS_FILE"
exit 1
