#!/usr/bin/env bash
# Commander Port PS4: abre um dump em pasta (eboot.bin + sce_sys/param.sfo) no fork commander/deck do bbport.
# Port nativo (sem emulador). Perfil leve do Deck: nível em ~/native/commander-exp/ps4_nivel (/ps4 qualidade),
# padrão "baixo"; 30 FPS e log de MangoHud; saves e bbport.ini isolados em ~/native/commander-exp/bb-data.
set -euo pipefail
JOGO=${1:?uso: rodar_port_ps4.sh <pasta do jogo com eboot.bin>}
EXP=$HOME/native/commander-exp
SRC=$HOME/native/commander-bloodborne
DATA=$EXP/bb-data
mkdir -p "$DATA" "$EXP/mangohud"
[[ -f $JOGO/eboot.bin && -f $JOGO/sce_sys/param.sfo ]] || { echo "Sem eboot.bin/sce_sys/param.sfo em $JOGO" >&2; exit 2; }
NIVEL=$(cat "$EXP/ps4_nivel" 2>/dev/null || echo baixo)
case $NIVEL in medio) RES=1280x800 ;; baixo) RES=1280x720 ;; minimo) RES=960x540 ;; *) RES=1280x720 ;; esac
# troca só output_res no bbport.ini, preservando o resto do arquivo do usuário
python3 - "$DATA/bbport.ini" "$RES" <<'PY'
import sys, pathlib
p, res = pathlib.Path(sys.argv[1]), sys.argv[2]
linhas = p.read_text().splitlines() if p.exists() else []
achou = False
for i, l in enumerate(linhas):
    s = l.strip()
    if s and s[0] not in "#;[" and "=" in s and s.split("=", 1)[0].strip() == "output_res":
        linhas[i] = f"output_res={res}"; achou = True
if not achou:
    linhas.append(f"output_res={res}")
p.write_text("\n".join(linhas) + "\n")
PY
export BB_DATA_DIR=$DATA BB_GAME_DIR=$(realpath "$JOGO") BB_SAVE_LOG=1 BB_MIRROR_VRAM_ONLY=1
export MANGOHUD=1 MANGOHUD_CONFIG="fps_limit=30,output_folder=$EXP/mangohud,autostart_log=1,log_duration=0"
echo "Commander Port PS4: $BB_GAME_DIR nível=$NIVEL res=$RES"
exec distrobox enter dcbuild -- env BB_DATA_DIR="$BB_DATA_DIR" BB_GAME_DIR="$BB_GAME_DIR" BB_SAVE_LOG=1 \
    BB_MIRROR_VRAM_ONLY=1 MANGOHUD=1 MANGOHUD_CONFIG="$MANGOHUD_CONFIG" bash "$SRC/run.sh" --play
