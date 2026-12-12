#!/bin/bash
# Copia para o Deck as cutscenes HD já prontas que ainda não estão lá (repetível). Uso: envia.sh deck@host [pasta local]
DECK=$1; ORIGEM=${2:-/d/DeckCommander/cutscenes/gow1}
K=~/.ssh/deck_commander_ed25519; DEST=native/ps2-auto/games/gow1/cutscenes_hd
JA=$(ssh -i $K "$DECK" "mkdir -p $DEST && ls $DEST") || exit 1
for f in "$ORIGEM"/*.mp4; do
  n=$(basename "$f")
  case "$n" in *.tmp.mp4) continue;; esac
  [ -f "$f" ] && ! grep -qxF "$n" <<< "$JA" || continue
  scp -q -i $K "$f" "$DECK:$DEST/$n.part" && ssh -i $K "$DECK" "mv $DEST/$n.part $DEST/$n" && echo "enviado $n"
done
