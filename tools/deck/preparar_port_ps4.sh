#!/usr/bin/env bash
# Prepara o port PS4 do Bloodborne no Steam Deck: fork Commander do bloodborne_linux (bbport), compilado do código-fonte.
# Sem emulação: RPCS3/shadPS4-emulador não fazem parte deste caminho (decisão do dono, 11/12/2026).
# Idempotente: cada etapa grava um marcador em ~/native/commander-exp/estado e é pulada se já concluída.
# Não toca em saves nem em jogos existentes. Log: ~/native/commander-exp/preparar.log
set -uo pipefail
RAIZ="$HOME/native/commander-exp"; EST="$RAIZ/estado"; LOG="$RAIZ/preparar.log"
mkdir -p "$EST"; exec >>"$LOG" 2>&1
echo "=== $(date -Is) início"
feito() { [ -f "$EST/$1" ]; }
marca() { date -Is > "$EST/$1"; echo "OK $1"; }

# --- PS4: fork Commander do bloodborne_linux (bbport) no distrobox dcbuild; branch local commander/deck ---
SRC="$HOME/native/commander-bloodborne"
if ! feito ps4_bb_fonte; then
  if [ -d "$SRC/.git" ]; then git -C "$SRC" pull --ff-only && git -C "$SRC" submodule update --init --recursive && marca ps4_bb_fonte
  else git clone --recursive https://github.com/ayozetr/bloodborne_linux "$SRC" && git -C "$SRC" switch -c commander/deck && marca ps4_bb_fonte; fi
fi
if feito ps4_bb_fonte && ! feito ps4_bb_build; then
  distrobox enter dcbuild -- bash -lc '
    pkgs="base-devel cmake ninja pkgconf git python python-gobject gtk4 libadwaita sdl3 vulkan-headers vulkan-icd-loader glslang spirv-headers spirv-cross ffmpeg boost fmt robin-map mangohud xxhash zydis miniz protobuf nlohmann-json openssl miniupnpc python-pillow ttf-dejavu libx11"  # lista do README do bloodborne_linux
    sudo -n pacman -Sy --noconfirm >/dev/null 2>&1; sudo -n pacman -S --needed --noconfirm vulkan-memory-allocator 2>/dev/null || true
    test -f /usr/local/include/vk_mem_alloc.h || { curl -fsSL https://raw.githubusercontent.com/GPUOpen-LibrariesAndSDKs/VulkanMemoryAllocator/v3.3.0/include/vk_mem_alloc.h -o /tmp/vk_mem_alloc.h && sudo -n install -m644 /tmp/vk_mem_alloc.h /usr/local/include/vk_mem_alloc.h; }  # VMA (MIT, AMD) fora dos repositórios do Arch
    test -f /usr/local/include/xbyak/xbyak.h || { rm -rf /tmp/xbyak && git clone -q --depth 1 https://github.com/herumi/xbyak /tmp/xbyak && sudo -n mkdir -p /usr/local/include/xbyak && sudo -n cp /tmp/xbyak/xbyak/*.h /usr/local/include/xbyak/; }  # xbyak (BSD-3, só cabeçalhos; AUR no README)
    sudo -n pacman -S --needed --noconfirm $pkgs || echo "AVISO: pacman sem sudo -n; seguindo com o que existe"
    cd "'"$SRC"'" && BB_LTO=OFF nice -n 10 bash ./build.sh' && marca ps4_bb_build || echo "FALHA ps4_bb_build (ver $LOG)"
fi
echo "=== $(date -Is) fim; estado: $(ls "$EST" | tr '\n' ' ')"
