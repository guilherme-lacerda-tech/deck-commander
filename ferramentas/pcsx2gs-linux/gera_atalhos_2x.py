# Gera os atalhos "nativo 2x" (GS do PCSX2 em 2x + pacote HD) dos 4 jogos no Deck.
import os
H = os.path.expanduser("~")
JOGOS = {  # jogo: (nome, serial, opções do ps2run, extra de ambiente)
    "gow1": ("God of War", "SCUS-97399", "--fullscreen --widescreen", "PS2_PCSX2GS_WIDE=1 PS2_MESH_SWAP=$HOME/native/modelos/kratos_sub1 PS2_CUTSCENE_HD=$HOME/native/ps2-auto/games/gow1/cutscenes_hd PS2_QUEDAS=$HOME/native-logs/quedas/gow1.log"),
    "gow2": ("God of War II", "SCUS-97481", "--fullscreen --widescreen", "PS2_PCSX2GS_WIDE=1"),
    "dmc3": ("Devil May Cry 3", "SLUS-21361", "--fullscreen --ntsc", ""),
    # SotC troca as cores da paleta em tempo real: aceita a chave só do desenho.
    "sotc": ("Shadow of the Colossus", "SCUS-97472", "--fullscreen", "PS2_PCSX2GS_TEX_BASE=1"),
}
for g, (nome, serial, opc, extra) in JOGOS.items():
    sh = f"{H}/Applications/{g}_nativo_2x.sh"
    env = (f"PS2_GS=pcsx2 PS2_SCALE=2 PS2_PCSX2GS_VSYNC=1 PS2_PCSX2GS_REMASTER=1 PS2_PCSX2GS_SERIAL={serial} "
           f"PS2_PCSX2GS_TEX=$HOME/native/ps2-auto/games/{g}/tex_hd {extra}").strip()
    open(sh, "w").write(f"""#!/usr/bin/env bash
# {nome} (port nativo) em 2x com o GS de placa do PCSX2 (libpcsx2gs) + texturas HD do pacote. Gerado por gera_atalhos_2x.py.
export XDG_RUNTIME_DIR="${{XDG_RUNTIME_DIR:-/run/user/1000}}"
LOG=~/native-logs/auto/jogar-{g}-2x-$(date +%Y%m%d-%H%M%S).log
exec distrobox enter dcbuild -- bash -lc 'cd ~/native/ps2-auto && exec env {env} ./build/native-{g}/ps2run --disc games/{g}/disc.iso {opc} --no-record --game-dir games/{g} --memcard games/{g}/{g}.ps2' > "$LOG" 2>&1
""")
    os.chmod(sh, 0o755)
    open(f"{H}/Applications/{nome} (nativo 2x).desktop", "w").write(
        f"[Desktop Entry]\nType=Application\nName={nome} (nativo 2x)\nExec={sh}\nTerminal=false\n")
    print("ok", g)
