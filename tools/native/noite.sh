#!/bin/bash
# Native Engine — tudo o que dependia do dono, em UMA aprovação (30/11). Rodar no PC (Git Bash):
#   bash tools/native/noite.sh            -> builds (WSL) + DMC3 do Deck + instalação no Deck
# Cada passo registra log em D:\DeckCommander\native\logs\ e pode ser rodado de novo (continua de onde parou).
set -u
DECK=${DECK:-}
if [ -z "$DECK" ]; then
  echo "Defina DECK=deck@<endereco-do-deck> antes de executar este script." >&2
  exit 2
fi
K=~/.ssh/deck_commander_ed25519
L=/d/DeckCommander/native/logs; mkdir -p "$L"
W() { MSYS_NO_PATHCONV=1 wsl -d Ubuntu -- bash -lc "$1"; }
passo() { echo "== $(date +%H:%M) $1"; }

passo "1/6 God of War (comunidade): captura dos microprogramas VU1/IRX do disco"
W "cd ~/native/gow-comunidade && python3 tools/linux/capture_microcode.py --iso /mnt/d/DeckCommander/native/discos/gow1-alinhado.iso" > "$L/gow-captura.log" 2>&1; echo "saída $?"

passo "2/6 God of War (comunidade): build final com VU1/IOP nativos"
W "cd ~/native/gow-comunidade && python3 scripts/build_linux.py --elf ~/native/gow1/SCUS_973.99 --jobs 12" > "$L/gow-build-final.log" 2>&1; echo "saída $?"

passo "3/6 God of War (automático, ps2-native-recomp) — para comparar com o da comunidade"
W "cd ~/native/ps2-auto && bash scripts/port.sh gow1 /mnt/d/DeckCommander/native/discos/gow1-alinhado.iso --native-only" > "$L/auto-gow1.log" 2>&1; echo "saída $?"

passo "4/6 Devil May Cry 1 (automático)"
W "cd ~/native/ps2-auto && bash scripts/port.sh dmc1 /mnt/d/DeckCommander/native/discos/dmc1.iso --native-only" > "$L/auto-dmc1.log" 2>&1; echo "saída $?"

passo "5/6 Devil May Cry 3 SE (o jogo novo): copia do Deck e gera o port automático"
D=/d/DeckCommander/native/discos/dmc3se.iso
if [ ! -s "$D" ]; then
  ssh -i "$K" "$DECK" 'cat /run/media/deck/LX512/Emulation/roms/ps2/Devil\ May\ Cry\ 3*.iso' > "$D.parcial" && mv "$D.parcial" "$D"
fi
W "cd ~/native/ps2-auto && bash scripts/port.sh dmc3se /mnt/d/DeckCommander/native/discos/dmc3se.iso --native-only" > "$L/auto-dmc3se.log" 2>&1; echo "saída $?"

passo "6/6 SoH (build Commander) no Deck, ao lado do oficial"
bash "$(dirname "$0")/instalar_soh.sh" "$DECK" > "$L/instalar-soh.log" 2>&1; echo "saída $?"

passo "fim — resumo dos logs:"
for f in "$L"/*.log; do printf '%-28s %s\n' "$(basename "$f")" "$(grep -aE 'error|Error|FAILED|ready|OK|conferido|atalho' "$f" | tail -1 | cut -c1-90)"; done
