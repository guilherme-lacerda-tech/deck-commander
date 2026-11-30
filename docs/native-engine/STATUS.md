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
  - O SCUS_973.99 do disco dublado tem SHA-256 902c543e…; o port comunitário só declara suporte a ec9397d2…. A dublagem alterou o executável e a recompilação segue em teste, sem compatibilidade confirmada.
  - Captura de microprogramas VU1 e módulos IRX bloqueada pela permissão automática; sem ela o VU1 é interpretado (~10 FPS).

## God of War — automático

- Estado: `EM_ENGENHARIA`
- Edição: Native
- Revisão de origem: PS2
- Pendências:
  - Port automático e comparação na mesma cena aguardam autorização para o experimento e teste físico no Deck.

## Devil May Cry 1 / Devil May Cry 3 Special Edition — automático

- Estado: `EM_ENGENHARIA`
- Edição: Native
- Revisão de origem: PS2

## God of War — comunidade

- Estado: `EM_ANALISE`
- Edição: Enhanced
- Revisão de origem: PS2
- Etapas comprovadas:
  - Snapshot do cache de cinemáticas: 3 entrada(s). A01MP01.PSS: chave=4e933f11b72ae37a5882cee0dff99047b49faf0488fd82b185d096f4dc7c162e|realesr-general-x4v3.pth|v1|tv, quadros=804, segundos=125.9, fps_processamento=6.39, entrada=640x480, saida=1440x1080, sha256_saida=c58fab5fcd31fdf2bcd530e9cb61b737bc8b24691170efc542728983af0f0561; A01MP01.PSW: chave=4e933f11b72ae37a5882cee0dff99047b49faf0488fd82b185d096f4dc7c162e|realesr-general-x4v3.pth|v1|tv, quadros=804, segundos=124.0, fps_processamento=6.49, entrada=640x480, saida=1440x1080, sha256_saida=c58fab5fcd31fdf2bcd530e9cb61b737bc8b24691170efc542728983af0f0561; A01MP02.PSS: chave=63de8ff0c894fcb4085da1e0c0ce6d30d06b860c83fe22f7e85f49a2797ecb21|realesr-general-x4v3.pth|v1|tv, quadros=998, segundos=154.0, fps_processamento=6.48, entrada=640x480, saida=1440x1080, sha256_saida=acd4ffeb1b7fed5962b656a56b32f1944835a50b8049a9cd2ad3e6e41d1720b7. Ainda em staging; não integrado ao runtime.
- Pendências:
  - Vídeos HD foram preparados em staging; o runtime ainda lê PSS/PSW do disco e não usa os arquivos externos.
