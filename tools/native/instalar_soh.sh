#!/bin/bash
# Native Engine — piloto SoH: instala o build Commander NO DECK, ao lado do oficial (não substitui nada).
# Uso (no PC): bash tools/native/instalar_soh.sh deck@<ip-do-deck>
# Rollback: ssh no Deck e `rm -rf ~/Applications/SoH-commander` (o atalho da Steam pode ser removido pela própria Steam).
set -euo pipefail
DECK=${1:?informe deck@ip}
PKG=/d/DeckCommander/native/pacotes/soh-commander-9.3.1
K=~/.ssh/deck_commander_ed25519
[ -f "$PKG/MANIFESTO.txt" ] || { echo "pacote incompleto: falta MANIFESTO.txt"; exit 1; }
ssh -i $K "$DECK" 'pgrep -x soh.elf >/dev/null && { echo "SoH aberto no Deck: feche antes"; exit 1; }; mkdir -p ~/Applications/SoH-commander'
tar -C "$PKG" -cf - . | ssh -i $K "$DECK" 'tar -C ~/Applications/SoH-commander -xf -'
ssh -i $K "$DECK" 'cd ~/Applications/SoH-commander && sha256sum -c --quiet <(grep -E "^[0-9a-f]{64} " MANIFESTO.txt) && echo "conferido: todos os arquivos batem com o MANIFESTO"
  ln -sf ~/Applications/SoH/oot.z64 oot.z64
  cd ~/deck-commander && python3 -c "
from dc import plugin_bridge; from dc.paths import get_paths
n=plugin_bridge.enqueue(get_paths(), [{\"AppName\": \"Zelda OoT — port nativo (build Commander)\", \"exe\": \"\\\"$HOME/Applications/SoH-commander/soh.sh\\\"\", \"StartDir\": \"\\\"$HOME/Applications/SoH-commander/\\\"\", \"LaunchOptions\": \"soh-commander\"}], with_art=False)
print(\"atalho pedido à Steam\" if n else \"atalho já existia\")"'
