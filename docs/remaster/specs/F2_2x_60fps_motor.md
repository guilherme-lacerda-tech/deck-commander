# F2 — 2x de resolução a 60 FPS no Deck (motor ps2-native-recomp)

Medições de 05/12/2026 à noite, GoW1, Deck a 15 W, trecho de jogo (luta no navio).

| Configuração | FPS no jogo |
|---|---|
| 1x | 60,0 (placa ~47% ocupada a 1040 MHz) |
| 2x | 41 (36–39 em cena cheia) |
| 2x + `PS2_FRAME_LATENCY=3` | **47** (melhor até agora) |
| 2x + latência 4 / mailbox / immediate | 41–42 (sem ganho) |
| 2x + `PS2_TILE=16` | 32 (pior) |
| 2x + `PS2_TILE=4` ou `PS2_GPU_STRIPS=2` (+ latência 3) | mais lentos na abertura (26–34); não chegaram ao jogo — inválido |

## Diagnóstico (provado)

- Amostras de pilha com gdb (40 amostras, `~/native/amostra2x.sh` no Deck): a thread de janela passa ~metade do
  tempo em `drmSyncobjTimelineWait` dentro do swapchain do wgpu = **esperando a placa terminar o quadro anterior**.
  O resto é trabalho de CPU do GS (`gpu::draw`, `write_packed_run`) e montagem de tiles.
- `PS2_GPU_WGPU_TIME`: o tempo dentro do wgpu é só ~0,2 ms; o "trabalho próprio" de ~26 ms inclui essa espera.
- Conta: placa ~18 ms/quadro em 2x (66% ocupada a 1600 MHz em quadros de 27 ms) + CPU ~10 ms sem sobreposição.
  Latência 3 sobrepõe parte → 47 FPS. Para 60 é preciso **baixar o custo da placa abaixo de ~14 ms**.

## Por que a placa pesa

O desenho padrão ("painter", `gs.wgsl`) pinta cada pixel num programa de computação que imita o chip do PS2.
Em 2x são 4x mais pixels → custo ~3,5x. Outros emuladores desenham com o rasterizador da placa.
O motor já tem esse caminho ("card path", `runtime/src/gs/gpu/hwdraw.cpp`, `PS2_GPU_HW=1`), mas:
1. só funciona na escala 1 (em 2x tudo volta ao painter);
2. ainda é mais lento que o painter (verificação de sobreposição + cópias entre imagens da placa e a memória emulada);
3. o "wide routing" travou o GoW2 por memória (alocação nova por escrita; correção sugerida no próprio arquivo).

## Tarefas de engenharia (ordem)

1. Medir o card path em 1x no Deck (AMD/RADV nunca foi testado): `PS2_GPU_HW=1` e o wide routing.
2. Corrigir a alocação por escrita (buffer persistente por tipo) — pré-requisito do item 3.
3. Habilitar o card path em escala 2 (as imagens da placa já guardam a escala em `hw::Context`).
4. Reduzir cópias placa ↔ memória emulada (leituras sob demanda).
5. Meta: 2x a 60 FPS estáveis com texturas HD; depois 3x/4x com redução para a tela (bordas lisas).

Critério de pronto: 60 FPS em ≥ 98% do tempo na luta do navio e no salão do GoW2, sem diferença de imagem
contra o painter (`scripts/hwdiff.py`).

## 06/12 — teste de ferramentas melhores (regra das 5 h)

Gravação do fluxo do GS do port (`PS2_GS_DUMP`, `runtime/src/gs/gsdump.cpp`, branch `remaster/card-path`):
GoW1, 7.200 quadros, 16,5 GB em `~/native/dumps/gow1.gsraw` no Deck. Formato "raw" do paraLLEl-GS/PCSX2.

**paraLLEl-GS** (Themaister, Vulkan compute, SSAA): replayer compilado no Deck com `--raw` e cronômetro por 300 vsyncs.

| Trecho | 1x | 2x | 4x |
|---|---|---|---|
| abertura (vsync 300–2100) | 5,5–7,5 ms | 8–11 ms | 8–11 ms |
| luta pesada (vsync 4800–5400) | 20–21 ms | 25,6–26,5 ms | 31–32 ms |

Cronômetros internos (`PGS_TS=1`): "Shading" domina (1x 24,6 s; 4x 58,2 s no total). Não é disco
(2,1 GB/s) nem CPU (62%). `--disable-sampler-feedback` não muda nada.
**Conclusão:** paraLLEl-GS é de precisão (pinta por pixel como o painter); 2x na luta = 26 ms ≈ painter (27 ms).
Não serve para 2x a 60 neste jogo. Próximo candidato: rasterizador de placa do PCSX2 (GS HW Vulkan),
que roda GoW1 a 2x/60 no Deck — validar tocando o mesmo fluxo convertido para `.gs` no PCSX2 2.6.3 do Deck.

**PCSX2 2.6.3 (GS de placa, Vulkan)** tocando o mesmo fluxo convertido (`raw2gs.py`, vsyncs 4700–5400 da luta,
873 MB, estado inicial zerado), config isolada em `~/native/pcsx2bench` (`run.sh ESCALA SEGUNDOS`, MangoHud):

| Escala | FPS médio | 1% mínimo | 0,1% mínimo | GPU |
|---|---|---|---|---|
| 1x | 373 | 224 | 192 | 45% |
| 2x | 277 | 117 | 55 | 72% |
| 3x | 182 | 81 | 74 | 82% |
| 4x | 122 | 49 | 46 | 85% |
| 6x | 56 | 23 | 22 | 90% |

Sem limite de velocidade. **ATENÇÃO:** foto posterior mostrou que vsync 4700–5400 (contagem de pacotes vsync) é a
abertura da tradução (STR Brasil), não a luta — estes números do PCSX2 app são da abertura. A luta é vsync 6000–7200.
(O replayer do paraLLEl-GS conta vsyncs de outro jeito: o fim dele, 4800–5400, é a luta — os 26 ms dele valem.)
Ressalva: o trecho começa sem a VRAM anterior (texturas antigas faltando) e o quadro ainda não foi
conferido em imagem (no modo jogo a janela não aparece; o dump de quadros do PCSX2 não aceitou a pasta).
**Decisão técnica:** o desenhador certo para 2x–3x a 60 é o rasterizador de placa do PCSX2 (GPL-3.0+),
embutido no motor como biblioteca (como fazem PS2Recomp-Fixer / jackass-ps2-recomp), alimentado com o mesmo
fluxo GIF/priv/vsync que o `gsdump.cpp` já grava. Consequência: as texturas HD precisam da chave do PCSX2
(hash do TEX0 + CLUT) em vez da nossa; o filtro vira um shader de pós-processamento do GS.

### Biblioteca `libpcsx2gs.so` (Linux/Vulkan) — feita hoje

Porte da ponte `pcsx2gs` do PS2Recomp-Fixer (GPL-3) para Linux/Vulkan, sobre o PCSX2 **oficial** (commit 646df00, sem
os truques do jogo deles). No Deck: `~/native/ext/pcsx2gs/linux` (CMakeLists.txt, `src/pcsx2gs_linux.{h,cpp}`,
`src/linux_stubs.cpp`, `src/pgs_replay.cpp`), PCSX2 em `~/native/ext/pcsx2`. Interface C: `pgs_open` (janela X11 ou
Wayland, escala, shaders, pasta de texturas HD do PCSX2), `pgs_gif`, `pgs_vsync(priv 8 KB)`, `pgs_read_fifo`,
`pgs_set_scale`, `pgs_snapshot`. Cuidado: os dados GIF precisam estar alinhados em 16 bytes.

Tocador `pgs_replay dump.gsraw ESCALA INICIO` com o fluxo inteiro do GoW1 (VRAM correta), **luta do navio**
(vsync 6000–7200, imagem conferida por foto):

| Escala | FPS médio | pior janela de 300 vsyncs |
|---|---|---|
| 1x | 105,6 | 11,6 ms |
| 2x | 96,3 | 12,3 ms |
| 3x | 67,7 | 16,1 ms |
| 4x | 40,9 | 26,7 ms |

**2x a 60 com folga (≈10 ms contra 27 ms do painter); 3x no limite.** Próximo: ligar no motor
(`PS2_GS_BACKEND=pcsx2`: mesmos ganchos do `gsdump.cpp` — transfer, privileged, vsync — e a janela do motor).
