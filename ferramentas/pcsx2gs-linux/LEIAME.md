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

## HD dos pacotes do motor (06/12/2026)
- `pcsx2-patch/DCEngineKey.h` + `pcsx2-patch/hd-motor.diff` (aplicar no PCSX2 oficial 646df00): o desenhador calcula a
  mesma chave de textura do motor nativo e troca pelo PNG do `textures_index.tsv` do pacote (`PS2_PCSX2GS_TEX=<pasta>`).
- 7ª coluna do índice = conferência do conteúdo inteiro (gerada por `dc/texverif.py` no `texhd instalar`).
- `PS2_PCSX2GS_TEX_BASE=1`: aceita a chave só do desenho (jogos que trocam a paleta em tempo real, ex. SotC).
- `PS2_PCSX2GS_TEX_LOG=1`: lista cada troca. `PS2_PCSX2GS_TEX_ASYNC=1`: carga em segundo plano (padrão: na hora).
- Trocas que estragam a imagem: `ferramentas/hd-verifica/bloqueia_trocas_ruins.py` acha e tira do índice sozinha.
- Depuração: `PS2_PCSX2GS_DUMPDRAW=<quadro>` salva cada desenho do quadro (`PS2_PCSX2GS_DUMPDIR`);
  `PS2_PCSX2GS_MEMDUMP=<vsync>` grava os 4 MB de memória de vídeo (`PS2_PCSX2GS_MEMDUMP_ARQ`).
- Causa do chiado no HUD do GoW1 (06/12): PNGs HD que não correspondiam à original (pacote velho) e IA estragando
  texturas minúsculas. Corrigido na fábrica: `dc/texhd.py checar_hd` (roda em todo `instalar`).

## Filtro de remaster (06/12/2026)
- `PS2_PCSX2GS_REMASTER=1` (ligado nos atalhos "nativo 2x"): nitidez adaptativa (CAS do PCSX2), bordas suaves (FXAA) e a
  correção de cor do filtro antigo do motor (brilho nas luzes, contraste, vivacidade, vinheta) como shader de tela `ps_remaster`.
- Ajustes: `PS2_PCSX2GS_CAS=<0-100>` (padrão 40), `PS2_PCSX2GS_FXAA=0/1`, `PS2_PCSX2GS_COR=0/1`.
- Custo medido no tocador (GoW1, luta do navio, 2x+HD): 98,5 → 92,5 FPS médios.
- Patch: `pcsx2-patch/filtro-remaster.diff` (enum `PresentShader::REMASTER`, TVShader 8, `present.glsl`).

## Chiado de "TV velha" (06/12/2026)
- Causa no motor (ps2-auto `runtime/src/gs/gs.cpp`): os registradores de tela iam direto e os desenhos pela fila; agora vão
  junto com o vsync. Dumps `PS2_GS_DUMP` gravados antes disso têm a ordem errada. `pgs_replay`: `PGS_SNAP_STEP=<n>`.
- Ferramenta: `ferramentas/hd-verifica/detecta_tv_velha.py` acha quadros de chiado nas fotos do tocador.

## Foto do que vai para a tela

`PS2_PCSX2GS_SNAP_FINAL=1` faz a foto passar pelo CAS e pelo shader (a foto comum é anterior). Roteiro pronto:
`foto_final.sh <pasta> <segundos> [VAR=valor]` no Deck (GoW1: HUD no vsync 7200; vídeos entre 1200 e 3000).

## Cuidados das texturas HD (06/12/2026)

- Alfa: nos pacotes do motor 255 = opaco; no GS 128 já é opaco. A ponte divide por 2 ao carregar.
- Textura com lado que não é potência de 2 (HUD): o motor guarda só as linhas usadas; a ponte testa essas alturas e usa
  `<nome>.pot.png` (preenchido até a potência de 2 por `dc/texhd.py`).
- Sombra pontilhada (preto/transparente alternados) vira risco no HD: `dc/texhd.py sombra_suave` troca por sombra translúcida.
