# Status — Native Engine

Gerado por `python -m dc.native relatorio` a partir do catálogo e das evidências persistentes.
Nenhum projeto abaixo é certificado sem o Quality Gate completo.

## Ship of Harkinian — Zelda: Ocarina of Time — comunidade

- Estado: `EM_ENGENHARIA`
- Edição: Native
- Revisão de origem: NTSC 1.2
- Etapas comprovadas:
  - Build do Ship of Harkinian 9.3.1 no WSL: 11 min 43 s, 12 threads.
  - Comparação estática com a AppImage oficial: compiladores, alvo de CPU, AVX2, tamanho e bibliotecas registrados; não é benchmark.
- Pendências:
  - Início, controles, áudio, save e FPS/frametime na mesma cena aguardam teste físico no Deck.
- Comparação: Comparação estática com a AppImage oficial: compiladores, alvo de CPU, AVX2, tamanho e bibliotecas registrados; não é benchmark.

## God of War — comunidade

- Estado: `EM_ENGENHARIA`
- Edição: Native
- Revisão de origem: PS2
- Etapas comprovadas:
  - Runtime e recompilação comunitária de 6.414 funções concluídos em 32 min, sem erros.
  - ELF do disco autorizado: SCUS_973.99, SHA-1 6ab75f15c753ea37fd6053690f82eba93f49ba2c.
  - O ISO dublado foi alinhado em cópia de trabalho; o original permanece intocado.
- Bloqueios:
  - Captura de microprogramas VU1 e módulos IRX bloqueada pela permissão automática; sem ela o VU1 é interpretado (~10 FPS).

## God of War — automático

- Estado: `EM_ENGENHARIA`
- Edição: Native
- Revisão de origem: PS2
- Pendências:
  - Port automático e comparação na mesma cena aguardam autorização para o experimento e teste físico no Deck.

## God of War — comunidade — Enhanced

- Estado: `EM_ANALISE`
- Edição: Enhanced
- Revisão de origem: PS2
- Etapas comprovadas:
  - Snapshot do cache de cinemáticas: 3 entradas (A01MP01.PSS, A01MP01.PSW e A01MP02.PSS), processadas para 1440x1080 em staging; não integrado ao runtime.
- Pendências:
  - Vídeos HD preparados em staging; o runtime ainda lê PSS/PSW do disco e não usa os arquivos externos.

## Devil May Cry 1 / Devil May Cry 3 Special Edition — automático

- Estado: `EM_ENGENHARIA`
- Edição: Native
- Revisão de origem: PS2
