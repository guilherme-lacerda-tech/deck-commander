#!/bin/bash
# foto_final.sh <pasta de fotos> <segundos> [VAR=valor...]: roda o GoW1 2x pelo roteiro e fotografa a saída APÓS o filtro.
export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/1000
OUT=$1; T=$2; shift 2
rm -rf "$OUT"; mkdir -p "$OUT"
CMD=$(sed -n "s/.*exec env \(.*\)' > .*/\1/p" ~/Applications/gow1_nativo_2x.sh | head -1)
VARS="${CMD%% ./build/*}"; BIN="./build/${CMD#* ./build/}"
distrobox enter dcbuild -- bash -lc "cd ~/native/ps2-auto && exec timeout -s INT $T env SDL_GAMECONTROLLER_IGNORE_DEVICES=0x28DE/0x1205 PS2_PAD_SCRIPT=$HOME/native/ferramentas/gow1_entra.pad PS2_PCSX2GS_SNAP=$OUT PS2_PCSX2GS_SNAP_FINAL=1 $VARS $* $BIN" > "$OUT.log" 2>&1
sleep 2; pkill -KILL -f "[b]uild/native-gow1/ps2run"
echo "$(basename $OUT): $(ls $OUT | wc -l) fotos"
