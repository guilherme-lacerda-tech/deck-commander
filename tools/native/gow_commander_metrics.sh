#!/usr/bin/env bash
# Entrada da Steam para o port experimental: preserva o status de saída do jogo
# enquanto o leitor registra os CSVs do MangoHud em ~/native-logs/gow/.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$ROOT/resumir_metricas.py" --game gow -- "$ROOT/gow_commander.sh" "$@"
