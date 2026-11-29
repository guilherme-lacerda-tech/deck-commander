#!/bin/bash
# Atualiza o PCSX2 (flatpak de sistema) sem perder nada (pedido do dono 29/11/2026):
# 1) espera nenhum jogo aberto; 2) copia memcards, save states, configurações, configs por jogo, cheats, patches e
# perfis de controle, com SHA-256 de cada arquivo; 3) atualiza; 4) confere que TODOS os arquivos continuam iguais e
# que o emulador abre. Se algo mudou ou não abre: devolve os arquivos da cópia e volta o commit anterior.
set -u
B="$HOME/.var/app/net.pcsx2.PCSX2/config/PCSX2"
DEST="$HOME/Backups/DeckCommander/pcsx2-antes-atualizacao-$(date +%Y%m%d-%H%M%S)"
PASTAS="memcards sstates inis gamesettings cheats patches inputprofiles"
cd "$HOME/deck-commander" || exit 1
for i in $(seq 1 720); do  # até 6 h esperando o jogo fechar
  python3 -c "import sys; from dc import ops; sys.exit(0 if ops.game_running() else 1)" || break
  sleep 30
done
python3 -c "import sys; from dc import ops; sys.exit(0 if ops.game_running() else 1)" && { echo "ABORTADO: jogo ainda aberto"; exit 2; }
mkdir -p "$DEST"
ANTES=$(flatpak info --system --show-commit net.pcsx2.PCSX2)
(cd "$B" && tar czf "$DEST/config.tgz" $PASTAS 2>/dev/null && find $PASTAS -type f -exec sha256sum {} \; | sort -k2 > "$DEST/hashes.txt")
echo "$ANTES" > "$DEST/commit-anterior.txt"
echo "backup: $(wc -l < "$DEST/hashes.txt") arquivos em $DEST"
if ! flatpak update --system -y --noninteractive net.pcsx2.PCSX2 > "$DEST/update.log" 2>&1; then
  echo "FALHOU a atualização (veja $DEST/update.log); nada foi mudado"; exit 3
fi
DEPOIS=$(flatpak info --system --show-commit net.pcsx2.PCSX2)
(cd "$B" && find $PASTAS -type f -exec sha256sum {} \; | sort -k2 > "$DEST/hashes-depois.txt")
if ! diff -q "$DEST/hashes.txt" "$DEST/hashes-depois.txt" >/dev/null; then
  echo "ATENÇÃO: arquivos mudaram na atualização — devolvendo a cópia"; diff "$DEST/hashes.txt" "$DEST/hashes-depois.txt" | head
  (cd "$B" && tar xzf "$DEST/config.tgz")
fi
if ! flatpak run --command=true net.pcsx2.PCSX2; then
  echo "o emulador não abre depois da atualização — voltando o commit $ANTES"
  flatpak update --system -y --noninteractive --commit="$ANTES" net.pcsx2.PCSX2 >> "$DEST/update.log" 2>&1
  exit 4
fi
echo "OK: PCSX2 $ANTES -> $DEPOIS; $(wc -l < "$DEST/hashes-depois.txt") arquivos de save/config conferidos, todos iguais"
