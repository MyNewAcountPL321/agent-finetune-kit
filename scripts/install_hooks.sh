#!/usr/bin/env bash
# =============================================================================
#  install_hooks.sh -- instaluje lokalne hooki git (nie sa wersjonowane).
#
#  Po co: .git/hooks/ nie trafia do repo, wiec kazdy po klonie musi je sobie
#  wlaczyc sam. Ten skrypt robi to jedna komenda.
#
#  Uzycie:
#    bash scripts/install_hooks.sh
#
#  Instaluje: pre-commit -> blokuje commit z prywatnymi danymi
#             (uzywa scripts/check_no_leaks.sh --staged)
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

HOOK="$ROOT/.git/hooks/pre-commit"

if [ ! -d "$ROOT/.git" ]; then
  echo "BLAD: to nie jest repozytorium git ($ROOT/.git nie istnieje)"
  exit 1
fi

cat > "$HOOK" <<'EOF'
#!/usr/bin/env bash
# Auto-instalowany przez scripts/install_hooks.sh
# Blokuje commit, jesli w plikach do commita sa prywatne dane (sciezki, IP, tokeny).
ROOT="$(git rev-parse --show-toplevel)"
PY="$(command -v python3 || command -v python || echo python)"
RC=0
bash "$ROOT/scripts/check_no_leaks.sh" --staged || RC=1
"$PY" "$ROOT/scripts/sanitize_lessons.py" --check >/dev/null 2>&1 || {
  echo "UWAGA: przyklady lekcji zawieraja kontekst produkcyjny:"
  "$PY" "$ROOT/scripts/sanitize_lessons.py" --check 2>&1 | head -10
  echo "  popraw: python scripts/sanitize_lessons.py"
  RC=1
}
exit $RC
EOF

chmod +x "$HOOK"

echo "zainstalowano: .git/hooks/pre-commit"
echo
echo "Test:"
bash scripts/check_no_leaks.sh --staged 2>&1 | tail -1
