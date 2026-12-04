# Handoff IA Local

## Pausa da fila de produto — 03/12/2026

- O proprietário substituiu temporariamente a fila de produto pela implantação
  da **Empresa Virtual**. Native Engine, Remaster, Commander Play, P0-NOME e
  experimentos permanecem preservados e suspensos.
- Checkpoint E0: `work/empresa-checkpoints/E0-20261203T115725/`, base
  `8028ab8570886fd4e29100f08f9cc224d847e125`, patch rastreado SHA-256
  `1F5F3ACB1C398C413D2B46A13F2EF2A11883F67EC9B2953001104E8BA99F1543`.
- Nenhum processo de jogo/port foi encerrado nesta pausa. Não retomar o
  backlog sem nova autorização explícita do proprietário.

## Consolidação mestre — 02/12/2026

- **Fonte de verdade:** `docs/governance/DIRETRIZES_PERMANENTES.md`; plano em
  `docs/execution/PLANO_MESTRE_2026-12-02.md`.
- **Retomada segura implementada:** estado JSON atômico em
  `dc/retomada_codex.py`, interface em `tools/pc/retomar-codex.ps1` e tarefa
  Windows `Deck Commander - Retomada Codex` (15 min). Estado inicial é
  `PARADA_MANUAL`; ela só usa `codex queue --thread ... --resume` depois de
  vínculo explícito, janela de cota conhecida e uma única decisão permitida.
- **Orquestração:** `dc/native/orquestracao.py` registra executor/modelo,
  duração, testes, sucesso e escalonamento. A fila existente continua sendo a
  única fila do Native Engine.
- **GoW:** o runtime entregue antes fica classificado como experimental e
  reprovado para entrega pelo relato de ~10 FPS, artefatos e aparência PS2.
  O candidato `gow-native-pc` v0.6.1 teve o `.text` do ELF dublado confirmado
  como compatível, mas ainda não foi instalado/testado no Deck; é somente
  baseline candidata, não um remaster.
- **Próximo passo:** concluir extensão da tarefa Native e testes; depois validar
  o candidato em isolamento e iniciar POC visual integrada de cena real.
- **Deck (preflight desta rodada):** o hostname respondeu, mas a verificação de
  chave SSH falhou. Nenhuma conexão foi aceita, nenhuma escrita foi feita e a
  baseline permanece pendente até o proprietário confirmar/corrigir a chave do
  host no dispositivo.
- **Validação desta rodada:** 78 testes focados passaram, assim como Ruff e
  `git diff --check`. `dc.native.compatibilidade` mede SHA-1 integral, SHA-256
  e SHA-1 de `.text`; `dc.native.poc_remaster` e a CLI recusam POC sem cena
  real integrada, proveniência, quatro comparações e medições físicas.
- **Commander Play:** L1/R1 agora também aceitam os códigos de teclado `L1`,
  `R1`, `GamepadL1` e `GamepadR1`, além de PageUp/PageDown e Gamepad API. A
  confirmação no hardware continua pendente porque a sessão SSH não foi aceita.

## Atualização de retomada — 02/12/2026

Este bloco substitui o estado operacional das anotações abaixo, que foram
produzidas antes da reconexão do Deck.

### Contexto e ownership

- Coordenador atual: Codex nesta retomada; nenhuma automação foi reativada.
- Histórico Claude lido: sessões `db9f0783-1543-444c-b486-b757eebc1aaa`
  e `0ab883c2-cb06-4a9a-abad-296cf0245f59`, datadas de 30/11 a 01/12.
- O checkout `C:/dev/dc-consolida` estava em
  `consolida/2026-11-28` / `df5745f`, sem diff rastreado e com artefatos
  locais não rastreados preservados.

### Evidência atual no Steam Deck

- **SoH Commander — instalado, íntegro, atalho existente preservado.** O
  manifesto conferiu 20.370 arquivos antes da alteração. O `soh.sh` atual
  chama o leitor de métricas, enquanto o lançador conferido foi preservado
  como `soh-native.sh`; o manifesto atualizado confere no Deck. Backup:
  `~/.local/state/deck-commander/code-checkpoints/soh-metrics-20261202/`.
- **GoW Commander — instalado como experimental.** O pacote contém apenas
  runtime, lançador e ferramentas; não contém ISO. Manifesto e dependências
  dinâmicas foram conferidos no Deck. A imagem original permaneceu intocada;
  uma cópia de trabalho alinhada foi criada dentro da instalação porque o
  arquivo montado tinha bytes além do volume ISO-9660 declarado.
- **Biblioteca Steam.** O item do SoH continua registrado. O pedido
  `gow-commander` foi processado pelo plugin e recebeu AppID; não há fila
  pendente.
- **Métricas.** Os dois lançadores Commander usam `resumir_metricas.py`,
  MangoHud e logs separados em `~/native-logs/soh/` e
  `~/native-logs/gow/`. A geração de resumo por CSV sintético passou no PC;
  ainda falta uma sessão física de jogo para produzir métricas reais.

### Commander Play

- `dc/play/play.js` foi atualizado no Deck com backup em
  `~/.local/state/deck-commander/code-checkpoints/play-input-20261202/`.
- A navegação aceita setas modernas e legadas, botões de D-pad, eixos 6/7 e
  valores analógicos do Steam Input. Os testes focados e a validação
  sintática passaram localmente.

### Commander Remaster

- O staging de cinemáticas do GoW foi auditado em 02/12: 106 referências,
  55 MP4s distintos e cerca de 1,9 GB, todos com hash correspondente ao
  cache. O estado é `STAGING_VALIDADO`; não houve instalação no Deck nem
  alteração do runtime.
- `dc.native.processamento_video.registrar_arquivo` agora recusa cache sem
  artefato existente, com hash divergente, caminho inseguro ou alias
  inconsistente. A próxima tarefa independente é derivar o perfil Deck da
  mestre TV sem reprocessar com IA.

### Pendências físicas e limites

1. Abrir os dois atalhos no Gaming Mode: SoH na mesma cena e GoW por cerca de
   cinco minutos. Conferir controles, áudio, save e os JSONs em
   `~/native-logs/{soh,gow}/`.
2. GoW continua **experimental**: a revisão dublada foi aceita de forma
   explícita para teste, mas ainda não há validação de campanha, dublagem,
   save ou desempenho no Deck.
3. Testar o D-pad no Commander Play após reabrir o atalho; a validação física
   continua necessária apesar da cobertura de teclado/Gamepad API.

## Tarefa [T01] - Confirmar ambiente, conexão e estado atual

**Estado:** Concluída

### Arquivos criados/alterados:
- HANDOFF_IA_LOCAL.md criado
- STATUS_RESUMO.md criado
- RESUMO_EXECUCAO.md criado

### Evidências:
- Ambiente Git Bash configurado
- Arquivo FILA_EXECUCAO_LOCAL.md localizado
- resumir_metricas.py encontrado em tools/native/
- bench_ia_local.py encontrado em tools/native/
- Teste de importação do resumir_metricas.py realizado com sucesso
- Análise do script instalar_soh.sh concluída
- Documentação PILOTO_SOH.md analisada

### Próximos passos:
- Testar conexão SSH com o Deck (não possível no momento)
- Verificar diretórios no Deck (não possível no momento)
- Verificar pacote SoH em D:/DeckCommander/native/pacotes/soh-commander-9.3.1 (não acessível no momento)
