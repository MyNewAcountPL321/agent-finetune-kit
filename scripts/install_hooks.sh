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
exec bash "$ROOT/scripts/check_no_leaks.sh" --staged
EOF

chmod +x "$HOOK"

echo "zainstalowano: .git/hooks/pre-commit"
echo
echo "Test:"
bash scripts/check_no_leaks.sh --staged 2>&1 | tail -1
