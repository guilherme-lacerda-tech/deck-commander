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
| RG505: plataformas (PSP, 3DS, GameCube, Master System, Genesis, GB, GBC) | IN_PROGRESS | 28/11: 2 ISOs PSP da memória interna → SD:PSP; PSP do Daijishō aponta só para SD:PSP (backup do banco em Download/dj-backup-20261128); sincronização total rodando (lenta: MD5 das ISOs). 3DS ganhou 9 itens vindos de primary:ROMS (regex aceita tudo): limpar e apontar para SD:3DS, que precisa ser escolhida na tela (permissão de pasta do Android). GC/MS/Genesis/GB/GBC idem |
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
| Bot único: tirar regras do bot antigo do RG505 (Codex/rg505-commander) | PENDING | agente já faz o status; falta instalar jogo pelo bot principal (fila do RG505) |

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
