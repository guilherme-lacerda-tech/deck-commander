#!/usr/bin/env bash
# Roda a suíte do Deck Commander numa cópia isolada no Deck (não toca na instalação).
# Uso no Deck: bash tools/deck_testes_isolados.sh [alvo-pytest]  (cwd = cópia isolada)
set -u
cd "$(dirname "$0")/.." || exit 2
PY="$HOME/.local/share/deck-commander/venv/bin/python"
ALVO="${1:-tests}"
LOG="$PWD/pytest.log"
{
  echo "INICIO $(date -Is) alvo=$ALVO"
  timeout 3000 "$PY" -m pytest -q -p no:cacheprovider "$ALVO"
  echo "FIM $? $(date -Is)"
} > "$LOG" 2>&1
