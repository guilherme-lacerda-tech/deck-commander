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
Próximo: blocos com MAIS vértices (mais lotes do VU1) — usar `pack/wad/mesh/dmacompiler` do god_of_war_browser.
