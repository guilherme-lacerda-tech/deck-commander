# Modelagem (troca de malha) — Deck Commander

Funciona assim:
1. `gowb -iso <disco> -gowversion 1 -refdump refs.tsv` (god_of_war_browser + `refdump.go` + `god_of_war_browser.diff`):
   hash de cada bloco REF de toda malha do disco. `REFDUMP_BLOCOS=<nó>` grava os bytes dos blocos desse nó.
2. No jogo, `PS2_MESH_LOG=<arquivo>` grava os blocos vistos; cruzar com refs.tsv diz qual malha está na tela
   (GoW1: Kratos = `R_HERO0/hero_0`, 21 blocos).
3. `python dc/malha_vif.py <blocos> <saída> --hashes h.txt --escala 1.25 --cor 200,40,40`: altera posições/cores.
4. `PS2_MESH_SWAP=<saída>` no motor troca os blocos pelo hash.

Sem jogador: `PS2_PAD_SCRIPT=gow1_entra.pad` + `SDL_GAMECONTROLLER_IGNORE_DEVICES=0x28DE/0x1205` (tira o controle do Deck
da porta 1) leva o GoW1 sozinho até a luta no navio.

Prova (06/12/2026): Kratos 25% maior e vermelho no jogo, animação e golpes normais.
## Subdivisão (mais triângulos)

`python dc/malha_sub.py <blocos originais> <saída> --hashes h.txt --niveis 1` (nível 0 = remontagem de conferência).
No Deck: `~/native/ferramentas/testa_malha.sh <saída> <fotos> 200`.

Kratos (06/12/2026): 5429 -> 21716 triângulos, 60 FPS (59,8-60 em 2x; só os primeiros 10 s caem para ~51), sem o erro
"XGKICK packet without an end".

Formato que custou caro descobrir:
- Pares de grupos (byte 5 do primeiro com 0x10): os vértices dos dois grupos vêm INTERCALADOS (A, B, A, B...), e o VU1
  anda de dois em dois. Ler em sequência troca os ossos; copiar a marca para um grupo comum trava o jogo.
- O limite do lote é G + 4n <= 244 (as matrizes ficam a partir de base+246). Os "programas 0x1258/0x1440" não são
  passadas diferentes: são pontos de retorno dentro do mesmo programa.
- Se os blocos originais se perderem, dá para recuperá-los do disco: casar os 16 primeiros bytes de um bloco do mesmo
  tamanho e conferir o hash FNV do motor.

Próximo: aplicar aos inimigos/armas (mesmo formato) e ligar a troca no atalho 2x do jogo.
