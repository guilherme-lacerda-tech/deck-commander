# pcsx2gs-linux — o GS de placa do PCSX2 como biblioteca do motor (Linux/Vulkan)

Licença: **GPL-3.0** (vem do PCSX2 e da ponte `pcsx2gs` do PS2Recomp-Fixer, github.com/w1284603830/PS2Recomp-Fixer).

- `compat/`: ponte original do Fixer (Windows/DX11). `HostStubs.cpp` foi adaptado para compilar no Linux
  (`#ifdef _WIN32` nos pedaços do Windows, `mmap` no lugar de `VirtualAlloc`).
- `linux/CMakeLists.txt`: compila o GS do PCSX2 **oficial** (commit 646df00, em `~/native/ext/pcsx2` no Deck) com o
  renderizador Vulkan e as fontes Linux do `common/`.
- `linux/src/pcsx2gs_linux.{h,cpp}`: interface C (`pgs_open`, `pgs_gif`, `pgs_vsync`, `pgs_read_fifo`, `pgs_set_scale`,
  `pgs_snapshot`). Os dados GIF precisam estar alinhados em 16 bytes.
- `linux/src/pgs_replay.cpp`: tocador de teste do fluxo gravado pelo motor (`PS2_GS_DUMP`).

Compilar no Deck (distrobox `dcbuild`, precisa de `shaderc` e `vulkan-headers`):

    cd ~/native/ext/pcsx2gs/linux && cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release && ninja -C build

No motor: `PS2_GS=pcsx2 PS2_SCALE=2` (branch `remaster/card-path`, `runtime/src/gs/gsdump.cpp`).
Variáveis: `PS2_PCSX2GS_LIB`, `PS2_PCSX2GS_RES` (shaders), `PS2_PCSX2GS_TEX` (texturas HD no formato do PCSX2),
`PS2_PCSX2GS_VSYNC` (0/1/2), `PS2_PCSX2GS_WIDE`, `PS2_PCSX2GS_SNAP=<pasta>` (foto a cada 600 vsyncs).

Medido no Deck (GoW1, luta do navio): 2x = 96 FPS médio no tocador; no jogo, 60 FPS travados em 2x.
