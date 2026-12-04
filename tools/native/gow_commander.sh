#!/usr/bin/env bash
# God of War Commander: usa somente o ISO já existente no Deck.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ISO="${GOW_ISO_PATH:-$ROOT/gow1-alinhado.iso}"

if [[ ! -r "$ISO" ]]; then
  printf 'ISO de trabalho alinhado indisponível: %s\n' "$ISO" >&2
  exit 2
fi

# A revisão dublada do dono é experimental; sem esta escolha explícita o
# lançador a rejeita em vez de fingir compatibilidade certificada.
export GOW_ACEITAR_REVISAO=1
exec python3 "$ROOT/gow_launcher.py" --no-gui --iso "$ISO" --runner "$ROOT/bin/ps2EntryRunner"
