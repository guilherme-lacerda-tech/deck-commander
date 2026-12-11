#!/usr/bin/env bash
# Prepara PS3 (RPCS3 + firmware oficial) e PS4 (bloodborne_linux compilado do código-fonte) no Steam Deck.
# Idempotente: cada etapa grava um marcador em ~/native/commander-exp/estado e é pulada se já concluída.
# Não toca em saves nem em jogos existentes. Log: ~/native/commander-exp/preparar.log
set -uo pipefail
RAIZ="$HOME/native/commander-exp"; EST="$RAIZ/estado"; LOG="$RAIZ/preparar.log"
mkdir -p "$EST"; exec >>"$LOG" 2>&1
echo "=== $(date -Is) início"
feito() { [ -f "$EST/$1" ]; }
marca() { date -Is > "$EST/$1"; echo "OK $1"; }

# --- PS3: firmware oficial da Sony no RPCS3 (flatpak) ---
if ! feito ps3_firmware; then
  if flatpak info net.rpcs3.RPCS3 >/dev/null 2>&1 && [ -f "$RAIZ/PS3UPDAT.PUP" ]; then
    if DISPLAY=:0 timeout 900 flatpak run net.rpcs3.RPCS3 --installfw "$RAIZ/PS3UPDAT.PUP"; then
      ls "$HOME/.var/app/net.rpcs3.RPCS3/config/rpcs3/dev_flash/sys/external" >/dev/null 2>&1 && marca ps3_firmware
    else echo "FALHA ps3_firmware (código $?)"; fi
  else echo "PULA ps3_firmware: RPCS3 flatpak ou PUP ausente"; fi
fi

# --- PS3: atalho experimental do GoW III (cópia já existente na área experimental) ---
GOW3="$HOME/Games/Commander-Experimental/ps3/BCES00510"
if ! feito ps3_atalho_gow3 && feito ps3_firmware && [ -f "$GOW3/PS3_GAME/USRDIR/EBOOT.BIN" ]; then
  L="$RAIZ/bin/commander-ps3-gow3.sh"; mkdir -p "$RAIZ/bin"
  printf '#!/usr/bin/env bash\n# COMMANDER — TESTES EXPERIMENTAIS: God of War III via RPCS3 (emulação, não port)\nexec flatpak run net.rpcs3.RPCS3 --no-gui "%s/PS3_GAME/USRDIR/EBOOT.BIN"\n' "$GOW3" > "$L"
  chmod +x "$L"
  command -v steamos-add-to-steam >/dev/null && steamos-add-to-steam "$L" && marca ps3_atalho_gow3 || echo "PULA atalho: steamos-add-to-steam indisponível (sessão gráfica?)"
fi

# --- PS4: bloodborne_linux (bbport) compilado do código-fonte no distrobox dcbuild ---
SRC="$HOME/native/bloodborne_linux"
if ! feito ps4_bb_fonte; then
  if [ -d "$SRC/.git" ]; then git -C "$SRC" pull --ff-only && git -C "$SRC" submodule update --init --recursive && marca ps4_bb_fonte
  else git clone --recursive https://github.com/ayozetr/bloodborne_linux "$SRC" && marca ps4_bb_fonte; fi
fi
if feito ps4_bb_fonte && ! feito ps4_bb_build; then
  distrobox enter dcbuild -- bash -lc '
    pkgs="sdl3 vulkan-headers vulkan-icd-loader cmake ninja pkgconf git python"
    sudo -n pacman -S --needed --noconfirm $pkgs || echo "AVISO: pacman sem sudo -n; seguindo com o que existe"
    cd "'"$SRC"'" && BB_LTO=OFF nice -n 10 ./build.sh' && marca ps4_bb_build || echo "FALHA ps4_bb_build (ver $LOG)"
fi
echo "=== $(date -Is) fim; estado: $(ls "$EST" | tr '\n' ' ')"
