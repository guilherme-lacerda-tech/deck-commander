# Cutscenes em HD no GoW1 (proposta, 06/12/2026)

## Medido
- Vídeos: `*.PSS` dentro de `PART1.PAK` (índice `GODOFWAR.TOC`, 24 bytes: nome[12], pak, tamanho, setor).
  56 únicos, 640x480 a 29,97 FPS, 84.379 quadros (47 min), 2,1 GB.
- Real-ESRGAN na RTX 3050 6 GB: `4xLSDIRCompactC3` ~0,6 s/quadro (14 h no total) — nítido e fiel (escolhido);
  `realesr-animevideov3-x2` ~0,3 s (cara de desenho); `4x_NMKD-Siax` ~6,5 s (~150 h, descartado).

## O que NÃO serve
- Trocar o vídeo no disco por outro: o jogo decodifica em 640x480; só limparia a compressão.

## Como fazer (troca na hora de tocar)
1. PC: extrair cada PSS, ampliar em blocos (retomável), gravar H.264 1280x960 com o nome do PSS.
2. Motor: reconhecer o vídeo pelos setores lidos do disco e contar os quadros que o IPU entrega (sincronismo exato).
3. `libpcsx2gs`: na apresentação, desenhar o quadro HD (decodificado pelo ffmpeg em outra thread) no lugar da imagem
   do jogo; sem arquivo HD ou fora de sincronia, mostrar o original. Áudio continua sendo o do jogo.

## Risco a conferir antes
- Se o jogo desenha legenda/ícone por cima do vídeo, a troca esconde. Conferir nas cenas com legenda ligada.

Estado (07/12): passo 1 pronto em `dc/cutscene_hd.py` (retomável; ~0,55 s/quadro, ~13 h), lote na fila do Gerente:
`python -m dc.cutscene_hd D:/DeckCommander/native/discos/gow1.iso D:/DeckCommander/cutscenes/gow1`.
Saída: `<NOME>_<lba>.mp4` + `manifesto.json` (lba, setores, quadros) para o motor reconhecer o vídeo. Passos 2 e 3 a fazer.
