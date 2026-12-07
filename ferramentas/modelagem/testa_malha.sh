#!/bin/bash
# testa_malha.sh <pasta de troca> <pasta de fotos> [segundos]: roda o GoW1 2x sozinho (roteiro de controle) com a troca de malha.
export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/1000
rm -rf "$2"; mkdir -p "$2"
CMD=$(sed -n "s/.*exec env \(.*\)' > .*/\1/p" ~/Applications/gow1_nativo_2x.sh | head -1)
CMD=$(echo "$CMD" | sed "s/PS2_MESH_SWAP=[^ ]* //")  # a troca testada é a do argumento
distrobox enter dcbuild -- bash -lc "cd ~/native/ps2-auto && exec timeout -s INT ${3:-200} env SDL_GAMECONTROLLER_IGNORE_DEVICES=0x28DE/0x1205 PS2_PAD_SCRIPT=$HOME/native/ferramentas/gow1_entra.pad PS2_MESH_SWAP=$1 PS2_PCSX2GS_SNAP=$2 $CMD" > "$2.log" 2>&1
sleep 2; pkill -f "[b]uild/native-gow1/ps2run"
echo "$(basename $1): $(ls $2 | wc -l) fotos; $(grep -c . $2.log) linhas de log; $(grep -ciE 'segfault|abort|falhou|error' $2.log) erros"
