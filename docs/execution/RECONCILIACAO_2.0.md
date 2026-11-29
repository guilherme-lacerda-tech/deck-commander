# Reconciliação da matriz de requisitos com o estado real (2.0 §39)

Data: 28–29/11/2026. Base: branch `consolida/2026-11-28` (worktree `C:/dev/dc-consolida`). Só documentação: nenhum
código, teste ou aparelho foi alterado nesta reconciliação.

Arquivo reconciliado: `docs/execution/MASTER_REQUIREMENTS.md`. Cada uma das 529 linhas (518 da tabela principal e 11
de continuidade C-01 a C-11) teve atualizados apenas o estado e a evidência. Requisito, fonte, módulo, dependência e
prioridade continuam como estavam.

## Regras aplicadas

| Estado | Quando foi usado |
|---|---|
| PENDING | Não foi encontrada implementação, ou a linha é um critério de aceite que ainda não foi cumprido. |
| IMPLEMENTED | Há código que faz o que a linha pede, sem teste automatizado específico. Nas linhas de processo (como trabalhar, investigar ou relatar), vale o documento que mostra a prática; a evidência cita esse documento. |
| UNIT_TESTED | Código mais um teste automatizado específico, citado na linha. Inclui testes de integração com serviços substituídos. |
| INTEGRATION_TESTED | Só quando `TEST_EVIDENCE.md`, `PLANO_2.0.md`, `RELATORIO_REASSUNCAO_2026-11-28.md`, `SISTEMA_E_PROGRESSO_2026-11-28.md` ou `EXECUTION_STATE.json` registra o requisito exercitado com serviço real, VM ou laboratório. |
| E2E_TESTED | Só quando um desses documentos registra o fluxo exercitado de ponta a ponta pelo Telegram real. |
| HARDWARE_VALIDATED | Só quando um desses documentos registra o requisito exercitado no Deck, no RG505 ou no PC reais. A suíte de testes rodando no Deck **não** conta: é UNIT_TESTED (OE-18-20). |
| BLOCKED_EXTERNAL | Depende de algo de fora: servidor Debian (não existe na rede do dono), o dono apertando botões ou jogando, a conta pessoal do RetroAchievements, o Deck do irmão, o POCO não conectado. |
| IN_PROGRESS | Linha composta em que parte está feita e parte não foi encontrada. A evidência diz qual parte falta. |

- Nas linhas compostas sem parte faltando vale o **menor** estado entre as partes. Exemplo: em OE-11-31 o Steam e o
  Decky estão validados no Deck, mas o SteamGridDB só tem teste unitário. A linha fica UNIT_TESTED.
- Na dúvida ficou o estado mais baixo.
- Não há percentual.

## (a) Contagem por estado

| Estado | Antes | Depois |
|---|---:|---:|
| PENDING | 527 | 52 |
| IN_PROGRESS | 2 | 21 |
| IMPLEMENTED | 0 | 121 |
| UNIT_TESTED | 0 | 252 |
| INTEGRATION_TESTED | 0 | 51 |
| E2E_TESTED | 0 | 3 |
| HARDWARE_VALIDATED | 0 | 20 |
| BLOCKED_EXTERNAL | 0 | 9 |
| **Total** | 529 | 529 |

Como ler os números:

- **IMPLEMENTED (121):** mais da metade são linhas de processo e de relatório. São elas OE-8, OE-18-39 a 47, OE-19,
  OE-20 e OE-23. Não indicam funcionalidade pronta para o usuário.
- **UNIT_TESTED (252):** tudo aqui foi provado só por teste automatizado. Nenhuma dessas linhas foi exercitada em
  hardware.
- **HARDWARE_VALIDATED (20):** são principalmente a aquisição por nome (P0-NOME, OE-11-2/8/12/25, OE-22-14), a
  preservação de saves nas instalações, o Doctor, o modo silencioso, o registro de aparelhos e a API por Tailscale.
- **INTEGRATION_TESTED do HomeLab:** foi tudo em laboratório Docker/WSL2. No servidor Debian real é BLOCKED_EXTERNAL.

## (b) Pares reconciliados (não viraram requisitos novos)

### Fidelity Mode × Smart Performance

- **Linhas antigas:** OE-16-21 a 26, DM-6-9, C-04.
- **Correspondem a:** 2.0 §12 (e §38, na parte de desempenho).
- **Componente único: desempenho por jogo.**
  - `dc/perfil.py`: modos Beleza, Desempenho, Retrô e Automático.
  - `dc/autotune.py`: sobe um passo de qualidade a cada medição lisa e volta um passo na primeira travada.
  - `dc/tdp_perfil.py` e `dc/tdp.py`: potência mínima comprovada por jogo.
  - `dc/perf.py`: telemetria.
  - `dc/desempenho.py`: Smart Performance. Junta o que foi aprendido e grava a versão do emulador em cada partida, para
    acusar regressão com pelo menos 2 partidas de cada lado.
- **Estado:** UNIT_TESTED (`tests/test_perfil.py`, `test_autotune.py`, `test_tdp_perfil.py`, `test_perf.py`,
  `test_desempenho.py`).
- **Sem validação em partida real:** a luta do DMC3 continua BLOCKED_EXTERNAL (C-04). Precisa de alguém jogando.

### Guardião de emuladores × Update Guardian 2.0

- **Linhas antigas:** OE-15-14 a 16, DM-5-8.
- **Correspondem a:** 2.0 §16.
- **Componente único: atualização de emuladores.**
  - `dc/guardiao.py`: testa cada atualização e, se quebrou, desfaz sozinho e guarda o histórico de versões.
  - `dc/emuladores.py`: `/emuladores` e `/emulador fixar|liberar|voltar`, usando o histórico do guardião. Numa
    instalação system (PCSX2), voltar de versão não é fingido.
  - `dc/versao_emulador.py`: avisa quando a versão muda entre duas aberturas.
  - `dc/desempenho.py`: aponta regressão por versão.
- **Estado:** UNIT_TESTED (`tests/test_guardiao.py`, `tests/test_emuladores.py`, `tests/test_versao_emulador.py`).
- **Partes de §16 sem código encontrado:**
  - consulta de changelog (item 3);
  - verificação de procedência (item 4);
  - aviso de versão nova dos emuladores AppImage, como o Lichii. Esse aviso está em `EXECUTION_STATE.json` →
    `proximo`.

### Backup × Time Machine

- **Linhas antigas:** OE-17-1 a 9, OE-17-27, DM-7-2, DM-7-3.
- **Correspondem a:** 2.0 §14.
- **São três camadas complementares, não duplicadas:**
  1. `dc/backup.py`: snapshot de configurações com manifesto, SHA-256, teste de restauração em sandbox e quarentena.
  2. `dc/copia_saves.py`: a Time Machine dos saves de cada jogo. Guarda as 5 últimas cópias antes de abrir o jogo e
     tem retenção por dias e semanas e `/saves proteger`.
  3. `dc/nuvem.py`: cópia fora do aparelho, feita com rclone.
- **Ponto de instalação:** `tools/checkpoint_deck.sh`.
- **Estado:**
  - Camadas: UNIT_TESTED (`tests/test_s2_backup.py`, `tests/test_copia_saves.py`, `tests/test_nuvem.py`).
  - Preservação de saves nas instalações: HARDWARE_VALIDATED (SISTEMA §4, OE-17-25).
- **Falta:** restauração comprovada em hardware (OE-22-9 IN_PROGRESS).

### Tradução × Tradução 2.0

- **Linhas antigas:** OE-12-1 a 55, DM-3-4 a 9, C-08.
- **Correspondem a:** 2.0 §17 e §18.
- **A ordem de §17 já existe em código:**
  1. oficial ou de terceiros: `dc/traducao/comunidade.py`, com a regra "comunidade primeiro";
  2. IA: `dc/traducao/ia.py`, com a cadeia index_translate → ollama_pc → ollama → github_models;
  3. fallback: a cópia fica ao lado do original (`tests/test_retro_original_fica.py`).
- **Estado:** os formatos estão UNIT_TESTED.
- **Ainda PENDING:**
  - validação dentro do jogo (OE-12-22);
  - validação visual (OE-12-49, C-08);
  - fluxo completo comprovado (OE-22-15).
- **Radar de traduções (§18):** não há monitoramento periódico no repositório. A busca da comunidade só roda quando o
  usuário pede.

### Pesquisa × Commander Intelligence

- **Linhas antigas:** OE-11-14 a 24, P0-NOME.
- **Correspondem a:** 2.0 §9, §10 e §11.
- **Componentes compartilhados:**
  - `dc/busca.py`: provedores (biblioteca, catálogo verificado, família, Internet Archive direto, Prowlarr), estado
    por fonte, identidade estável e sessão com prazo.
  - `dc/descobrir.py`: melhores por plataforma ou gênero, `/parecidos`, `/franquia` e `/comparar` (função
    `versoes`), todos pelo Wikidata.
  - Cada resultado de descoberta leva à busca (🔎).
- **Estado:**
  - Busca: E2E_TESTED. "god psp" foi testado no Telegram real (SISTEMA §4).
  - `/parecidos` e `/franquia`: INTEGRATION_TESTED, com o Wikidata real (PLANO).
  - `/comparar`: UNIT_TESTED (`tests/test_parecidos.py::test_versoes_com_nota_por_plataforma`).
- **Pendência (§36):** a descoberta ainda depende só do Wikidata.

### Biblioteca × Commander Universal

- **Linhas antigas:** OE-11-31 a 40, DM-3-2, C-03.
- **Correspondem a:** 2.0 §7, §23, §24 e §26.
- **Integração atual:**
  - `dc/library.py`: um launcher fixo mais o mapa, com AppID estável.
  - `dc/biblioteca.py`: os jogos do EmuDeck não entram sozinhos.
  - `dc/universal.py`: lê o mapa e os batimentos dos aparelhos (Deck e RG505 pelo `tools/pc/rg505_agente.py`). Monta a
    biblioteca única, os estados do backlog e as coleções por estado.
- **Estado:**
  - Biblioteca única: INTEGRATION_TESTED (205 jogos únicos, 41 em Deck+RG505; PLANO).
  - Registro de aparelhos: HARDWARE_VALIDATED.
  - Atalhos: UNIT_TESTED. A abertura pelo Steam está validada no Deck (`EXECUTION_STATE.json`, e2e_telegram).

## (c) Rastreabilidade dos pedidos novos

Nenhuma linha nova foi criada na matriz. Quando a seção já tem linhas, a tabela aponta para elas. Seções sem linha
correspondente estão marcadas "sem linha". Quando for preciso, elas podem virar requisitos novos, desde que não
repitam as linhas citadas.

### Pedido 2.0 (`docs/specs/DECK-COMMANDER-2.0-PEDIDO.md`)

| § | Tema | Módulos | Linhas da matriz | Estado real (menor entre as partes) e evidência |
|---|---|---|---|---|
| 4.1 | RG505 | `tools/pc/rg505_agente.py`, `dc/universal.py` | sem linha | IN_PROGRESS. PSP ok; 3DS, GC, MS, Genesis, GB e GBC pedem pasta na tela; RetroArch, emuladores e DNS pendentes (PLANO Fase 1) |
| 4.2 | DMC3 e desempenho | `dc/perf.py`, `dc/autotune.py` | C-04, OE-19-11 | BLOCKED_EXTERNAL (precisa de alguém jogando a luta) |
| 4.x | Save states L4/R4/L5/R5 | `dc/retro_hacks.py` | OE-15-18 a 24, C-02 | UNIT_TESTED; aceite BLOCKED_EXTERNAL (dono apertando os botões) |
| 5 | Commander Core | `homelab/` | OE-10-*, DM-2-* | BLOCKED_EXTERNAL (Debian); laboratório INTEGRATION_TESTED (TEST_EVIDENCE) |
| 6 | Bot único | `dc/bot.py`, `dc/universal.py` | sem linha | IN_PROGRESS. Instalar no RG505 pelo bot principal está HARDWARE_VALIDATED; aposentar o bot do RG505 está PENDING (PLANO Fase 2) |
| 7 | Commander Universal | `dc/universal.py` | OE-11-31 a 40, OE-14-4 | INTEGRATION_TESTED (biblioteca única); aparelhos HARDWARE_VALIDATED (PLANO) |
| 8 | Game Passport | `dc/dedup.py` (match_key), `dc/busca.py` (metadados) | OE-9-4, OE-11-21 a 23 | IN_PROGRESS. Identidade e região/revisão existem; não há passaporte permanente com franquia, mídia e hash juntos |
| 9 | Commander Intelligence | `dc/descobrir.py` | sem linha | INTEGRATION_TESTED (`/parecidos` com Wikidata real; PLANO) |
| 10 | Pesquisa e descoberta 2.0 | `dc/busca.py`, `dc/descobrir.py` | OE-11-2, OE-11-14 a 24 | E2E_TESTED (SISTEMA §4) |
| 11 | Comparador de versões | `dc/descobrir.py` (`versoes`), `/comparar` em `dc/bot.py` | sem linha | UNIT_TESTED (`tests/test_parecidos.py`) |
| 12 | Smart Performance | `dc/desempenho.py`, `dc/autotune.py` | OE-16-21 a 26, DM-6-9 | UNIT_TESTED (par Fidelity, item b) |
| 13 | Commander Doctor | `dc/health.py`, `dc/universal.py` | OE-9-17, OE-21-3 | HARDWARE_VALIDATED (`/saude` real no Deck; PLANO) |
| 14 | Time Machine | `dc/copia_saves.py` | OE-17-1 a 6, OE-13-18 | UNIT_TESTED (par Backup, item b) |
| 15 | Smart Storage | `dc/armazenamento.py`, `dc/espaco.py` | OE-9-19, OE-18-22 | INTEGRATION_TESTED (PLANO); falta um download real recusado |
| 16 | Update Guardian 2.0 | `dc/emuladores.py`, `dc/guardiao.py` | OE-15-14 a 16, DM-5-8 | IN_PROGRESS. Código existente UNIT_TESTED; changelog e procedência não encontrados |
| 17 | Tradução 2.0 | `dc/traducao/` | OE-12-*, DM-3-4 a 9 | IN_PROGRESS. Formatos UNIT_TESTED; validação dentro do jogo PENDING |
| 18 | Radar de traduções | `dc/traducao/comunidade.py` | OE-12-39 | IN_PROGRESS. Busca da comunidade UNIT_TESTED; radar periódico não encontrado |
| 19 | Radar de ports e emuladores | `dc/ports_radar.py`, `dc/ports_nativos.py`, `dc/ports_atualizar.py` | sem linha | UNIT_TESTED (`tests/test_ports_radar.py`, `test_ports_nativos.py`, `test_ports_atualizar.py`). A atualização de port está HARDWARE_VALIDATED (Bananza 0.5.3 → 0.5.4; PLANO). O aviso de AppImage de emulador está pendente |
| 20 | Commander Travel | `dc/viagem.py` | sem linha | UNIT_TESTED (PLANO) |
| 21 | Fila inteligente | `dc/fila.py`, `dc/silencioso.py` | OE-9-3, OE-9-11 | UNIT_TESTED; `/fila` real no Deck (PLANO) |
| 22 | Modo silencioso | `dc/silencioso.py` | OE-9-18, OE-17-24 | HARDWARE_VALIDATED (PLANO) |
| 23 | Backlog inteligente | `dc/universal.py` | sem linha | UNIT_TESTED (PLANO) |
| 24 | Modo surpresa | `dc/universal.py` | sem linha | UNIT_TESTED (PLANO); falta validar pelo Telegram |
| 25 | Franquias | `dc/descobrir.py` | sem linha | INTEGRATION_TESTED (Wikidata real; PLANO) |
| 26 | Coleções inteligentes | `dc/universal.py`, `dc/tabs.py` | OE-11-38 | UNIT_TESTED (`tests/test_universal.py::test_colecoes_por_estado`) |
| 27 | Commander Achievements | `dc/conquistas.py` | C-06 | UNIT_TESTED; aceite BLOCKED_EXTERNAL (conta do dono) |
| 28 | Diário e estatísticas | `dc/diario.py` | sem linha | HARDWARE_VALIDATED (resumo real no Deck; PLANO) |
| 29 | Lista de desejos | `dc/desejos.py` | sem linha | UNIT_TESTED (PLANO) |
| 30 | Commander Multiplayer | `dc/multiplayer.py`, `dc/netplay.py` | OE-15-7, DM-5-6 | UNIT_TESTED (`tests/test_multiplayer.py`) |
| 31 | Instalação em lote | não encontrado | sem linha | PENDING |
| 32 | Migração e novos aparelhos | `dc/export.py`, `tools/pc/rg505_agente.py` | OE-21-8 | UNIT_TESTED; agente do RG505 HARDWARE_VALIDATED (PLANO) |
| 33 | Perfis de usuário | papéis dono/convidado em `dc/bot.py` | OE-17-17 | IN_PROGRESS. Papéis UNIT_TESTED (`tests/test_papeis.py`); bibliotecas, saves e histórico por usuário, classificação indicativa e filtro infantil não encontrados |
| 34 | Saúde dos aparelhos | `dc/universal.py`, `dc/health.py` | OE-9-17 | HARDWARE_VALIDATED (PLANO) |
| 35 | Decky completo | `decky-plugin/`, `dc/painel.py` | OE-13-* | IN_PROGRESS. Faltam cheats, RPC versionada e adaptador da API interna do Steam |
| 36 | Melhorias técnicas | — | OE-13-28, OE-17-21/22 | IN_PROGRESS. Busca com cache e fallback está UNIT_TESTED. PENDING: bot disponível com o Deck desligado (depende do Core), bot do RG505 duplicado, fontes além do Wikidata |
| 37 | Segurança e isolamento | `dc/test_runner.py`, `dc/api.py`, `dc/safe_extract.py` | OE-17-* | IN_PROGRESS. Isolamento de testes INTEGRATION_TESTED (VM bubblewrap; TEST_EVIDENCE); API HARDWARE_VALIDATED; SBOM e auditoria de dependências PENDING |
| 38 | Aprendizado contínuo | `dc/desempenho.py`, `dc/autotune.py`, `dc/tdp_perfil.py` | OE-16-26 | IN_PROGRESS. Desempenho aprendido UNIT_TESTED; avaliações pessoais e consumo de recursos não encontrados |

### Pedido Mobile (`docs/specs/DECK-COMMANDER-2.0-MOBILE-PEDIDO.md`)

| § | Tema | Módulos | Linhas da matriz | Estado real e evidência |
|---|---|---|---|---|
| 1 | Ecossistema oficial | `dc/universal.py`, `dc/api.py`, `mobile/` | — | IN_PROGRESS |
| 2 | Regra de sincronização (catálogo ≠ arquivos) | `dc/api.py` | OE-14-25 | HARDWARE_VALIDATED (API v1 no Deck; PLANO); `tests/test_api.py` |
| 3 | Catálogo universal | `dc/universal.py` | OE-11-31 | INTEGRATION_TESTED (PLANO) |
| 4–6 | App Android, interface, página do jogo | `mobile/` | sem linha | HARDWARE_VALIDATED no RG505 com Android 12 (PLANO); falta o POCO (BLOCKED_EXTERNAL) |
| 7–11 | Commander Stream, anfitriões, experiência, qualidade, streaming remoto | `dc/pc_remoto.py` (só PC → Deck) | OE-14-17 a 21, DM-3-11 | PENDING (PLANO: inventariar o Sunshine). O PC → Deck existente está UNIT_TESTED |
| 12 | Instalação local × streaming | — | sem linha | PENDING |
| 13–14 | Telegram com destinos múltiplos e fluxos | `dc/bot.py`, `dc/busca.py` | sem linha | INTEGRATION_TESTED (PLANO; `tests/test_busca_bot.py`); falta tocar os botões no Telegram real |
| 15 | Instalação sob demanda no celular | `mobile/` | sem linha | BLOCKED_EXTERNAL (POCO não conectado) |
| 16 | Gerenciamento de armazenamento | `dc/armazenamento.py` | OE-9-19 | IN_PROGRESS. Deck INTEGRATION_TESTED; celular PENDING |
| 17 | Liberar espaço sem perder progresso | `dc/espaco.py` | sem linha | BLOCKED_EXTERNAL no celular (PLANO) |
| 18 | Proteção contra sincronização incorreta | `dc/saves_regra.py`, `dc/saves_sync.py` | OE-14-12, 14-15, 14-22, 14-23 | UNIT_TESTED |
| 19–20 | Continuidade de gameplay, saves durante streaming | — | sem linha | PENDING (PLANO) |
| 21 | Commander Android Agent | `tools/pc/rg505_agente.py`, `mobile/` | sem linha | IN_PROGRESS. O agente do RG505 pelo PC está HARDWARE_VALIDATED; o agente no próprio Android não foi encontrado |
| 22 | Emulação no POCO X7 Pro | — | sem linha | BLOCKED_EXTERNAL |
| 23 | Configurações por aparelho | `dc/dispositivos.py` | OE-11-41 | IMPLEMENTED (sem teste próprio) |
| 24–25 | Smart Performance Mobile, controles | — | sem linha | PENDING |
| 26 | Recursos equivalentes ao Deck | `mobile/` | — | IN_PROGRESS |
| 27 | Funcionamento offline | `mobile/` (cache) | sem linha | HARDWARE_VALIDATED no RG505 (PLANO) |
| 28–29 | Android em background, preferências de rede | — | sem linha | PENDING |
| 30 | Segurança do aplicativo | `dc/api.py` (token por aparelho, só Tailscale/127.0.0.1) | OE-14-6, OE-17-18 | HARDWARE_VALIDATED (PLANO) |
| 31 | Aquisição e transferência autorizadas | `dc/api.py`, `dc/universal.py` | OE-11-*, OE-14-25 | UNIT_TESTED (idempotência em `tests/test_api.py`); instalação no RG505 HARDWARE_VALIDATED |
| 32 | HomeLab como central | `homelab/` | OE-10-* | BLOCKED_EXTERNAL (Debian) |
| 33 | API compartilhada | `dc/api.py` | OE-9-14 | HARDWARE_VALIDATED (PLANO) |
| 34–35 | Testes obrigatórios e critérios de aceite do app | `tests/test_api.py`, `mobile/` | — | IN_PROGRESS (falta o POCO) |
| 36–38 | Ordem, autonomia, objetivo | — | — | não são requisitos verificáveis |

## (d) PENDING de maior impacto

Em ordem de impacto para o uso real. Entre parênteses, as linhas que cada item fecha.

1. **Tradução validada dentro do jogo, incluindo um jogo recém-baixado** (OE-12-22, OE-12-49, OE-22-15; C-08 só
   tem unitário). A tradução é o componente prioritário (OE-12-1) e nenhuma passou por validação em jogo.
2. **Rollback comprovado numa instalação existente** (OE-22-10; C-07 só unitário).
3. **Cheats pelo painel do Decky** (OE-13-16, C-11; DM-5-5 IN_PROGRESS).
4. **Vulnerabilidade conhecida:** a senha do qBittorrent do RG505 Commander está em texto, fora do repositório
   (OE-22-8; RELATORIO_REASSUNCAO §13).
5. **Painel Decky:** RPC versionada e adaptador para a API interna do Steam com detecção de incompatibilidade
   (OE-13-5, OE-13-28). O frontend é JS puro, não TypeScript (OE-13-3).
6. **Aquisição por link autorizado enviado pelo usuário** (OE-11-3). Hoje só são aceitas as URLs fixadas no
   catálogo.
7. **Verificação por DAT No-Intro/Redump** (OE-11-27, DM-2-4). Hoje só existe o SHA-256 fixado no catálogo.
8. **HomeLab:** monitoramento, backup, restore, rollback e 1Password (OE-10-19 a 22, OE-10-24). Isso pode ser
   adiantado no laboratório antes de existir servidor.
9. **SBOM e auditoria de dependências** (OE-17-21, OE-17-22).
10. **Streaming:**
    - reconexão (OE-14-20);
    - retorno seguro (OE-14-21);
    - inventário do Sunshine e da GPU (OE-8-14, OE-8-17).

Outros PENDING:

- Quick Resume com 3 jogos (DM-6-2) e medições do Quick Resume (OE-16-3);
- rewind com orçamento de RAM (OE-16-14);
- HDMI-CEC (OE-16-16, 16-17, DM-6-7);
- fallback de vibração por áudio (OE-16-19, 16-20);
- save scumming (OE-15-4);
- falta de memória e emulador travado (OE-18-30, 18-33);
- consumo de recursos (OE-18-17);
- benchmarks (OE-23-15);
- relatório e auditoria finais (OE-23-3, 23-23 a 25).

Fora da matriz e ainda sem linha:

- instalação em lote (2.0 §31);
- streaming e continuidade do pedido Mobile (§7–§12, §19–§20).

## Limites desta reconciliação

- O mapeamento foi feito lendo nomes de função, docstrings e nomes de teste, sem rodar a suíte. Um UNIT_TESTED quer
  dizer que existe teste específico; não quer dizer que a suíte passou neste commit. O último resultado registrado é
  1092 ok, 4 pulados em `b91d3c8` (RELATORIO_REASSUNCAO §15).
- As linhas OE-8 (inventário) são tarefas de diagnóstico. Ficaram IMPLEMENTED quando há inventário documentado e
  UNIT_TESTED quando `dc/inventory.py` coleta o item com teste.
- Itens validados só no laboratório ou na VM não foram promovidos a HARDWARE_VALIDATED.
