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
