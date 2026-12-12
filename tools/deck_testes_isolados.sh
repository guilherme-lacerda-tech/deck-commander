#!/usr/bin/env bash
# Roda a suíte do Deck Commander numa cópia isolada no Deck (não toca na instalação).
# Uso no Deck: bash tools/deck_testes_isolados.sh [args do pytest...]  (cwd = cópia isolada)
set -u
cd "$(dirname "$0")/.." || exit 2
PY="$HOME/.local/share/deck-commander/venv/bin/python"
LOG="$PWD/pytest.log"
{
  echo "INICIO $(date -Is) args=${*:-tests}"
  timeout 3000 "$PY" -m pytest -q -p no:cacheprovider "${@:-tests}"
  echo "FIM $? $(date -Is)"
} > "$LOG" 2>&1
