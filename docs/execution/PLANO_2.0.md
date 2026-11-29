# Plano de execução — Deck Commander 2.0

Pedido original, na íntegra: `docs/specs/DECK-COMMANDER-2.0-PEDIDO.md` (28/11/2026). Este arquivo diz **em que ponto
estamos**; quem retomar o trabalho lê este arquivo, `EXECUTION_STATE.json` e `BLOCKERS.md` e continua do item marcado
como EM ANDAMENTO, sem replanejar.

Estados usados: PENDING · IN_PROGRESS · IMPLEMENTED · UNIT_TESTED · INTEGRATION_TESTED · E2E_TESTED ·
HARDWARE_VALIDATED · BLOCKED_EXTERNAL · UNSUPPORTED_PROVEN · COMPLETE. Sem percentuais inventados.

## Já feito antes da 2.0 (base preservada)

1.0.0 no Deck (28/11): busca multiplataforma, descobrir por plataforma/tema, ports nativos com atualização
automática, /capas, /conquistas configurar, /configurar, atualização automática, instalador com ajuda remota.
Aprovação item 1 (atualizar ports pelo Telegram) — HARDWARE_VALIDATED: Bananza 0.5.3 → 0.5.4 pelo próprio
sistema em 28/11, saves conferidos (falha anterior: passo de shaders sem tela; corrigido em 3070391).

## Fase 1 — Estabilização (em andamento)

| Item | Estado | Observação |
|---|---|---|
| Visual do plugin Decky sem "cara de IA" | HARDWARE_VALIDATED (tela inicial e Qualidade vistas no Deck, 28/11) | telas internas ainda prolixas: revisar texto tela a tela na Fase 5 |
| RG505: plataformas (PSP, 3DS, GameCube, Master System, Genesis, GB, GBC) | IN_PROGRESS | 28/11: PSP OK (35 no Daijishō; causa: 5 plataformas apontavam para RG505-Library/ROMS sem permissão do Android e a sincronização falhava e recomeçava sem parar, 350% de CPU). 3DS: aceita só arquivos de 3DS, 9 itens errados removidos; o Pokémon X em SD:3DS ainda precisa da pasta escolhida na tela. GC/MS/Genesis/GB/GBC: pastas a escolher na tela. Backups do banco: Download/dj-backup-20261128 e ...b |
| RG505: RetroArch, atualização de emuladores com backup | PENDING | |
| RG505: bot separado → bot principal; rg505_sync sem pasta ".ISO" | PENDING | |
| RG505: DNS/AdGuard sobrevivem a reinício e troca de rede | PENDING | precisa reiniciar o aparelho |
| DMC3 engasgo (Vergil) | BLOCKED_EXTERNAL | precisa de alguém jogando a luta para medir; coletor de métricas pode ser preparado antes |
| Save states L4/R4/L5/R5, 10 estados | PENDING | validação pede o dono apertando os botões |
| Bananza: sombras quadriculadas, painel de dicas vazio | PENDING | agora na 0.5.4: reavaliar antes de mexer |
| Reconciliar os 533 itens de MASTER_REQUIREMENTS.md | PENDING | mapear cada linha para módulo/teste/evidência; juntar duplicados (Fidelity×Smart Performance etc.) |

## Fase 2 — feito em 28/11

| Item | Estado | Evidência |
|---|---|---|
| Registro de aparelhos (/dispositivos, online/offline, última comunicação, espaço, bateria, nº de jogos) | HARDWARE_VALIDATED | Deck e RG505 reais no Deck: 64 + 182 jogos (dc/universal.py, tests/test_universal.py) |
| Agente do RG505 no PC (tools/pc/rg505_agente.py), endereços fora do Git | HARDWARE_VALIDATED | "ok: 182 jogos, bateria 68%" no log do PC; agendamento a cada 10 min BLOQUEADO (precisa do dono) |
| Biblioteca única (/meusjogos com filtros, /instalados, /zerados, /pendentes, /jogando, /favoritos, /traduzidos, duplicados entre aparelhos) | INTEGRATION_TESTED | 205 jogos únicos, 41 em Deck+RG505 |
| Estados do backlog (/marcar, "zerei X"), nunca abandona sozinho | UNIT_TESTED | |
| /oquejogar e /surpresa com filtros, frases comuns | UNIT_TESTED | falta validar pelo Telegram |
| Instalar no RG505 pelo bot principal (/instalar <jogo> = rg505, "instala X no RG505") — melhoria 2 | HARDWARE_VALIDATED | Super Tilt Bro (homebrew) Deck → PC → RG505, tamanho conferido, RG505 182 → 183 |
| Aviso de espaço antes de baixar (melhoria 7) | INTEGRATION_TESTED | dc/armazenamento.py; falta um download real recusado |
| Fila com prioridade: /fila, /prioriza, /pausar, /retomar, /cancelar (melhoria 8) | HARDWARE_VALIDATED (/fila real no Deck) | dc/fila.py |
| Bot único: aposentar o bot antigo do RG505 (Codex/rg505-commander) | PENDING | status e instalação já no bot principal; faltam busca de tradução/comunidade e acordar o PC |

## Fases 3–5 — feito em 28/11 (noite), implantado 21:30

| Item | Estado | Evidência |
|---|---|---|
| Modo silencioso: jogo aberto limita downloads e põe IA/tradução/qBittorrent em prioridade baixa; testes/backup esperam (§22) | HARDWARE_VALIDATED | no Deck: limite 0 → 3 MB/s e CPUWeight/IOWeight 10 em 2 serviços; ao fechar, 0 e 100 |
| Diário e resumo semanal: duração de sessão no launch.log, /resumo, domingo 20h (melhoria 6, §28) | HARDWARE_VALIDATED (resumo real gerado no Deck) | dc/diario.py |
| Doctor: /saude de todos os aparelhos, problemas do RG505 pelo agente, alertas sem repetir e "resolvido" (§13, §34) | HARDWARE_VALIDATED (/saude real no Deck) | |
| Lista de desejos com radar 1x/dia (§29) | UNIT_TESTED | dc/desejos.py |
| Modo viagem: /viagem <dias> [jogos], pausa atualizações automáticas (§20) | UNIT_TESTED | dc/viagem.py |
| Buscar e baixar pelo painel do Decky (melhoria 10) | HARDWARE_VALIDATED (busca "anguna" no Gaming Mode: 3 resultados, "Você tem") | baixar pelo painel ainda não exercitado de verdade |
| /parecidos (Wikidata: franquia, estúdio, gêneros, com motivo) (melhoria 5, §9) | INTEGRATION_TESTED (Wikidata real a partir do PC) | DMC3 → DMC 1/2/4, Onimusha, Sekiro, Bayonetta |
| /franquia em ordem de lançamento (§25) | INTEGRATION_TESTED (Wikidata real) | Wikidata incompleto: o bot avisa |
| Time Machine: retenção por idade + /saves proteger (§14) | UNIT_TESTED | 2 falhas de projeto pegas pelos testes antigos e corrigidas antes de implantar |

Correção achada na validação: a detecção de "jogo aberto" contava o rclone dos saves (caminho com "DuckStation") como jogo; agora ignora ferramentas de arquivo (dc/ops.py, tests/test_jogo_aberto.py).

## Madrugada de 29/11 — implantado no Deck (1284 testes no próprio Deck, revisão 16/16)

| Item | Estado | Evidência |
|---|---|---|
| Update Guardian dos emuladores: /emuladores, /emulador fixar/liberar/voltar, histórico de versões; volta de versão não finge em instalação system (PCSX2) (§16) | HARDWARE_VALIDATED (/emuladores real: 8 emuladores, atualização do PCSX2 esperando) | dc/emuladores.py |
| Smart Performance: versão do emulador por partida, aviso de regressão, /desempenho (§12) | HARDWARE_VALIDATED (/desempenho real do DMC3: partida de 29/11, 64 fps, pior 1% 59, 11,3 W, liso) | dc/desempenho.py |
| Coleções no Steam pelos estados marcados (§26) | UNIT_TESTED | aparecem quando o dono marcar algum jogo |
| /multiplayer (§30) | UNIT_TESTED | BLOCKED_EXTERNAL para validação: Deck do irmão |
| Telas do painel: Saúde, Resumo, Desejos, Viagem (§35) | UNIT_TESTED | |
| Radar de ports novos (§19), /comparar (§11), radar de traduções a cada 30 dias (§18), perfis dono/convidado (§33) | UNIT_TESTED (radar e /comparar também contra GitHub/Wikidata reais a partir do PC) | |
| Matriz de 529 requisitos reconciliada com evidência por linha (§39) | COMPLETE | docs/execution/RECONCILIACAO_2.0.md: 52 PENDING, 21 IN_PROGRESS, 121 IMPLEMENTED, 252 UNIT_TESTED, 51 INTEGRATION_TESTED, 3 E2E, 20 HARDWARE_VALIDATED, 9 BLOCKED_EXTERNAL |

## 29/11 de madrugada (2ª parte) — implantado (1297 testes no Deck, revisão 16/16)

| Item | Estado | Evidência |
|---|---|---|
| Cheats no painel e /cheats (base do RetroArch, nome exato, PT) | UNIT_TESTED; base achada no Deck | falta jogo comercial (PENDENCIAS_DO_DONO.md) |
| Conferência por DAT No-Intro/Redump (/verificar, /dats baixar) | UNIT_TESTED | falta baixar DATs |
| Bot do RG505 no repositório, segredos com DPAPI, sync sem pasta ".ISO" | HARDWARE_VALIDATED (config real migrado, bot religado do repo) | tools/pc/rg505 |
| SBOM + OSV | COMPLETE | docs/SBOM.md: 0 vulnerabilidades |
| PC como anfitrião de streaming no /dispositivos | HARDWARE_VALIDATED | Sunshine pronto, RTX 3050, quicksync |
| Contrato do painel versionado | UNIT_TESTED | |

**Tudo o que depende do dono: `docs/PENDENCIAS_DO_DONO.md`.**

## 2.0 Mobile (pedido em docs/specs/DECK-COMMANDER-2.0-MOBILE-PEDIDO.md)

| Item | Estado | Evidência |
|---|---|---|
| Commander API v1 (dc/api.py): só Tailscale/127.0.0.1, token por aparelho, pareamento /parear, /revogar, idempotência, catálogo ≠ arquivos | HARDWARE_VALIDATED | PC → Deck por Tailscale: sem token 401; pareado lista a biblioteca; código não reusa; revogado volta a 401 |
| App Android nativo 0.1.0 (mobile/): pareamento, início, biblioteca com cache offline, página do jogo, estado do aparelho | HARDWARE_VALIDATED (RG505, Android 12) | falta no POCO (precisa USB/ADB uma vez — mobile/README.md) |
| Destinos múltiplos no Telegram (☑ Deck / ☐ RG505 / Celular), Só no catálogo, RG505 recebe pelo Deck | INTEGRATION_TESTED | falta tocar os botões no Telegram real |
| Instalação sob demanda NO celular, abrir emulador, liberar espaço | PENDING | depende do POCO conectado |
| Commander Stream (Sunshine/Moonlight, anfitriões, Wake-on-LAN) | PENDING | inventariar Sunshine no PC |
| Continuidade de saves entre aparelhos | PENDING | |

## Fases 2–6 (restante)

Ordem e conteúdo exatamente como §40 do pedido. Primeiro da Fase 2: inventário do servidor Debian (Commander Core) —
só migrar algo depois do inventário, com rollback; o Deck continua funcionando sozinho.

Melhorias aprovadas (§3) e onde caem: 2 (instalar no RG505 pelo bot) e 9 (saves do RG505 na nuvem) → Fase 2;
7 (espaço antes de baixar) e 8 (fila com prioridade) → Fase 2/3 (Smart Storage, fila); 3, 4, 5 → Fase 4;
6 (resumo semanal) e 10 (pesquisa/instalação pelo Decky) → Fase 5.

## Intervenções humanas (lista única)

- DMC3: jogar a luta com o Vergil com o coletor ligado (quando ele existir).
- Save states: apertar L4/R4/L5/R5 num jogo e dizer se o histórico ficou certo.
- Servidor Debian: dizer se ele existe/está ligado e como acessar (IP Tailscale ou usuário SSH).
- Irmão: Deck dele precisa rodar o instalador 1.0 e mandar o IP 100.x.
- PC: criar a tarefa agendada do agente do RG505 (bloqueada para mim por ser mudança permanente no Windows).
- POCO X7 Pro: Tailscale instalado + depuração USB ligada e cabo no PC uma vez (passo a passo em mobile/README.md).
