#!/usr/bin/env bash
# Entrada da Steam para a cópia Commander do SoH; não toca na instalação oficial.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$ROOT/resumir_metricas.py" --game soh -- "$ROOT/soh-native.sh" "$@"
