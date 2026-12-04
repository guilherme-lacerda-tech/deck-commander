# Diretrizes permanentes — Deck Commander

Este é o resumo canônico e operacional das diretrizes do proprietário para
o projeto. A fonte integral é `Deck_Commander_Prompt_Mestre.txt`, recebida em
02/12/2026 (SHA-256 `3311566c2a319698f72b866f4046e4f29fc4713735ca3777a5f4d9757226455d`).
Em conflito, estas diretrizes prevalecem sobre instruções locais anteriores.

## Regras inegociáveis

- Trabalhar de forma autônoma, com estado persistente, evidências, checkpoints,
  testes proporcionais e resultado honesto. Preservar trabalhos, saves,
  instalações oficiais, credenciais e alterações locais já existentes.
- Usar IA local e ferramentas locais para execução repetível; Codex coordena,
  audita e assume apenas escalonamentos justificados. Cada tarefa registra
  entradas, saídas, dependências, orçamento, modelo/executor, testes e motivo
  de escalonamento.
- Retomada automática do Codex só é permitida por interface oficial e somente
  para uma sessão CLI explicitamente vinculada ao projeto. Nunca contornar
  cota, cobrança, login, aprovação, credenciais, API privada ou UI frágil.
  Parada manual, tarefa concluída, erro, aprovação pendente, rede e estado
  indeterminado bloqueiam nova tentativa.
- O Native Engine é a orquestração única: fila persistente, leases, heartbeat,
  pausa, cancelamento, retry limitado, recuperação, recursos e evidências.
  Não criar serviços paralelos sem necessidade.
- "Remastered" não significa FPS, upscale ou emulação. Exige baseline nativa
  certificada e modernização visual/sonora/funcional real, preservando a
  jogabilidade clássica. Comparar original, emulado, port comunitário e edição
  Commander com critérios e medições reproduzíveis.
- Steam Deck/Linux x86-64 é o alvo inicial: controles, Gaming Mode, 1280x800
  quando viável, 60 FPS sustentados e medições físicas são requisitos de
  certificação; jamais declarar validação sem a evidência correspondente.
- God of War 1 é o piloto. A referência visual é contemporânea, sem copiar
  assets protegidos de God of War 2018/Ragnarök. Um port comunitário só pode
  ser chamado de candidato/Enhanced até uma POC de cena real e os gates de
  remaster serem aprovados.

## Estado de aplicação

- Plano vigente: `docs/execution/PLANO_MESTRE_2026-12-02.md`.
- Fila e continuidade: `FILA_EXECUCAO_LOCAL.md` e `HANDOFF_IA_LOCAL.md`.
- Retomada segura: `dc/retomada_codex.py` e `tools/pc/retomar-codex.ps1`.
- Métricas de orquestração local: `dc/native/orquestracao.py`.
- Arquitetura e critérios de produto: `docs/native-engine/ARQUITETURA.md`,
  `docs/native-engine/DIRETRIZ_REMASTER.md` e `docs/native-engine/REMASTER.md`.

Este documento não transforma hipótese em fato: o painel/planejamento deve
sempre distinguir implementado, medido, pendente, bloqueado e experimental.
