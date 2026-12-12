# GoW1 — F1 (60 FPS no Deck): diagnóstico de 05/12/2026

Medido no Deck com o jogador simulado do próprio port (`gow_simular.sh`: `GOW_PAD_TEST` + `GOW_PAD_GUION` + `GOW_GOD_MODE`,
cena reproduzível da luta no convés com chuva) + `GOW_PERF_DIAG=1` + `perf record` (vigia `gow_perf_vigia.sh`).

| Medida | Valor |
|---|---|
| Lógica (partida do dono, 5,5 min, hidra) | 12,9 FPS média, 98% < 45 |
| Lógica (simulação, após 40 s, 2 rodadas) | 11,7 e 13,5 FPS |
| GameThread por janela de 5 s | EE 0,9 s + VU1 1,1 s + GS (front) 2,5 s + IOP 0,45 s = saturada |
| GSThread por janela de 5 s | upload 3,1 s + espera 1,8 s |
| GPU | 55–65% a ~800 MHz — sobra |
| Limite de energia do APU | 12 W (máx. 29 W); CPU a ~2,4 GHz |

## Causas encontradas (ordem de ganho provável)
1. **Apresentação compartilhada só existe no Windows** (`gs_gl.cpp`: no Linux `CaptureHostContext(){}`/`Active(){return false;}`).
   No Deck todo quadro faz leitura da GPU + reenvio ("RAM frames"). Tarefa: portar para EGL/GLX com contexto compartilhado.
2. **Build genérico** `-march=x86-64-v2` (sem AVX2/FMA); o Windows da comunidade usa `/arch:AVX2 /fp:fast`. Build v3 em teste.
3. **Front do GS na GameThread**: `GS::vertexKick` 5,5%, `processGIFPacket` 2,9%, `processVIF1Data` 3,9% (perf).
4. **VU1**: `VU1Interpreter::runNative` 7,3% + `recordReplay` 2% (verificar se a gravação de replay está ligada sem necessidade).
5. **Som** na GameThread: `SoundEngine::step` 2,9% + envelope/decodificação ~1,6%.
6. Limite de 12 W (configuração do dono) — testar 15 W só com autorização.

Observação: o loop espera VBlank, então o FPS anda em degraus (60/30/20/15/12). Hoje ~83 ms por quadro; 60 FPS = 16,7 ms (5x).
Tentativas da comunidade que **não** ajudaram (research-log): VU1 em thread própria (`PS2X_VU1_HILO`, mais lento), ACC em registrador.

## Listras ("sombra pela metade")
Conhecidas na comunidade: a grade do passe de neblina/DOF foi corrigida (patch `gs-fog-hires`, já no nosso build); seguem abertas
linhas horizontais fracas na borda de sombra e traços verticais em corredores escuros, ausentes na escala 1 (só com resolução
aumentada). Ferramentas prontas para caçar: `GOW_GS_HW_DISPDUMP`, `GOW_GS_HW_SKIPSIG/SKIPTBP`, `GOW_GS_HW_VERTDUMPSIG`, `GOW_GS_REPLAY_TRACE`.

## Virada de 05/12/2026 (noite): recompilador universal `ps2-native-recomp` no Deck
Gerado **no próprio Deck** (distrobox `dcbuild`, AVX2), a partir do disco dublado do dono, em ~25 min, sem nenhum ajuste para o jogo.
Mesma cena (luta no convés com chuva), roteiro por quadro (`--press`), velocidade lida do título da janela (quadros do jogo), 15 W:

| Rodada | Luta: FPS médio | Mínimo | % do tempo ≥ 58 |
|---|---|---|---|
| limpa | **60,0** | 59,5 | **100%** |
| primeira | 57,3 | 22,5 (um tranco de carregamento) | 87% |
| com fotos a cada segundo (gravação pesa) | 45,5 | 40,8 | 8% |

CPU ~230% (multithread), GPU ~6% em resolução nativa → sobra quase toda a GPU para o visual.
Port da comunidade na mesma cena: 11,7–13,5 FPS. **Decisão:** a base da fábrica para PS2 passa a ser o `ps2-native-recomp`;
a apresentação compartilhada Linux do port antigo fica suspensa. Fotos que provam a cena: `scratchpad/fotos/mosaico.png` (local, não publicar).
Falta medir: resolução 2x/widescreen, som, controles do Deck, tranco de carregamento, campanha além da 1ª luta.
