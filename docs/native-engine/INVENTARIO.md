# Native Engine — inventário real (N-A, medido em 30/11/2026 00h pelo Claude)

Medido com comandos, não presumido. Atualize quando mudar.

## PC de engenharia (Acer Nitro V15)
| Item | Valor medido |
|---|---|
| CPU | Intel Core i5-13420H — 8 núcleos / 12 threads |
| RAM | 31,7 GB — WSL liberado para 24 GB + 8 GB de swap e 12 CPUs em `%UserProfile%\.wslconfig` (30/11, pedido do dono; antes 15 GB) |
| GPU | NVIDIA GeForce RTX 3050 6 GB Laptop, driver 621.01 (CUDA disponível no Windows; dentro do WSL `nvidia-smi` vê a GPU) |
| Disco | C: 91 GB livres · D: 208 GB livres · WSL `/` 948 GB livres (disco virtual) |
| Sistema | Windows 11 Home + WSL2 **Ubuntu 26.04 LTS** (12 CPUs no WSL) |
| WSL — ferramentas | gcc 15.2, clang 21.1, cmake 4.2, ninja, SDL2, ccache, vulkan-tools (instalados pelo Claude em 30/11; antes só python3 3.14 e git 2.53): build-essential, clang, cmake, ninja-build, pkg-config, libsdl2-dev, mesa-utils, vulkan-tools, ccache (log `/tmp/apt-native.log` no WSL) |
| Ollama (IA local) | `qwen3-coder:30b` (18 GB, MoE — o mais forte para código; roda com CPU+GPU), `qwen2.5-coder:7b` (4,7 GB, rápido), `qwen2.5:7b`, `qwen2.5vl:7b` (visão: ler telas/screenshots de jogo) |
| Uso pelo dono | a GPU é usada para jogos e streaming (Sunshine): o laboratório só roda pesado quando ela estiver livre |

**IA local — como chamar sem lixo de terminal:** API `http://127.0.0.1:11434/api/generate` (o `ollama run` mistura
códigos de cor na saída). Medido 30/11: `qwen2.5-coder:7b` gerou ~100 linhas de teste em ~2 min, mas errou a
interface do módulo (inventou atributos) — serve para rascunho; revisão e testes reais são obrigatórios.

## Steam Deck (alvo da Fase C)
| Item | Valor medido |
|---|---|
| CPU | AMD Custom APU 0405 (Zen 2), 8 threads; instruções: **avx2, fma, bmi2, sse4_2** (sem AVX-512) |
| GPU | AMD VanGogh (RDNA 2) |
| RAM | 14 GB visíveis (memória compartilhada com a GPU) |
| Sistema | SteamOS 3.9.5, kernel 7.2.7-valve2 |
| Disco | /home 1,9 TB, 1,1 TB livres |
| Ferramentas | gamescope, mangohud (medição de FPS/frametime), vkcube |

## Consequências para a arquitetura
- Build de alvo Linux x86-64 no WSL com `-march=znver2` (ou `x86-64-v3`) — nada de AVX-512.
- Medição de desempenho OFICIAL só no Deck (mangohud com log CSV: frametime, 1%/0,1% lows), nunca no PC.
- Modelos grandes (30b) só com a GPU livre; tarefas pequenas no 7b.
