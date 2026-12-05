# Reconciliação da fila de auditoria (AUD-001..039, M01–M09) — 05/12/2026

Fonte: `D:/DeckCommander/handoff-claude/ANEXOS/13_FILA_AUDITORIA_EXECUTAVEL.csv` (manifesto com hash em `AUD-001_manifesto_handoff.json`).
Estado do repositório no momento: commit 2146453; worker com 149 tarefas (143 CONCLUIDA, 5 FALHOU por limite de modelo, EV-022 aguardando o dono).

Legenda: **COBERTO** = evidência existe e atende o critério · **PARCIAL** = parte existe, falta o indicado · **ABERTO** = não iniciado.
Esforço: P (horas), M (~1 dia de IA local), G (vários dias).

| ID | Marco | Estado | Evidência que já existe | O que falta | Esforço |
|---|---|---|---|---|---|
| AUD-001 | Governança | COBERTO | `AUD-001_manifesto_handoff.json` (43 arquivos, sha256) | — | — |
| AUD-002 | Git/backup | COBERTO | `AUD-002_git.json` (HEAD, 15 worktrees, nada staged) | — | — |
| AUD-003 | Worker V3 | COBERTO | heartbeat/pid/log no runtime; 149 tarefas terminadas; queda por `PermissionError` corrigida em `arquivo_json.gravar` | — | — |
| AUD-004 | Continuidade | PARCIAL | `test_org_014_017_021`, `test_emp_018`; worker parado e religado 4× em 05/12 sem perda | teste de suspensão/hibernação e de morte no meio de tarefa | P |
| AUD-005 | Matrizes | PARCIAL | testes nomeados `emp_0xx`/`org_0xx` | tabela requisito→implementação→teste→artefato gerada automaticamente | M |
| AUD-006 | Fila | COBERTO | `fila.json` 149 tarefas; bloqueios classificados por EV-004 | — | — |
| AUD-007 | Evidências | PARCIAL | EV-021 recalculou 117 artefatos e conferiu hashes | conferir os manifestos antigos do lab-v2 um a um | P |
| AUD-008 | Executor | COBERTO | `test_empresa_worker_patches` (fora do escopo, sem permissão, patch inválido); auditoria pega artefato adulterado | — | — |
| AUD-009 | QA independente | COBERTO | G02 `audit_assisted` com oráculo oculto e casos reservados; `test_org_001` | — | — |
| AUD-010 | Estado | PARCIAL | gravação atômica com repetição; `dc/lock.py` | teste com duas instâncias do worker na mesma fila | P |
| AUD-011 | Runtime | COBERTO | `dc/empresa_gates.py` (58f5390, 2146453); 10 gates concluídos | — | — |
| AUD-012 | Status | PARCIAL | EV-019 deriva contagens de result.json (115/7/0) | contadores "profissional" e "ALVO" dependem de AUD-023/036 | P |
| AUD-013 | LAB V3 | COBERTO | 123 provas reconciliadas; 5 falhas por limite real | — | — |
| AUD-014 | G02 | COBERTO | G02 passou com candidato correto e defeituosos | — | — |
| AUD-015 | E09 | PARCIAL | E09 aprovada | caso novo assimétrico de row-major | P |
| AUD-016 | B03/B06/B11/B12 | PARCIAL | B06/B12 requalificadas; B11 frágil; B03 limite | causa específica escrita por perfil | P |
| AUD-017 | C01/C02 | PARCIAL | ambas requalificadas em caso inédito | prova de pesquisa/decisão (depende de AUD-019) | M |
| AUD-018 | Modelos | PARCIAL | `AUD-018_modelos.json`; EV-005/007 e EV-018 | VRAM/duração por papel e fallback medido | P |
| AUD-019 | Professor C02 | ABERTO | — | radar + PESQ-01..07 conforme emenda 15–20 dos PDFs | G |
| AUD-020 | Reaproveitamento | ABERTO | — | comparar Inspect/OpenHands/Aider/OpenCode/LangGraph/MCP (exige pesquisa web: pedir autorização) | M |
| AUD-021 | Conhecimento | ABERTO | contratos curtos no catálogo | contratos reais por especialidade (Estatuto + adendo) | G |
| AUD-022 | Ferramentas | PARCIAL | executor de patch com permissões; EV-023 com `--allowedTools` | timeout/validação/log genéricos de chamada de ferramenta | M |
| AUD-023 | Competência individual | ABERTO | só microprovas (`screen_*`) | casos profissionais por família e perfil (teoria, prática, adversarial, reservado) | G |
| AUD-024 | Plataforma/engine | ABERTO | — | fixtures D/E/F autorizadas | G |
| AUD-025 | Arte e visual | PARCIAL | EV-024 com controles sintéticos | rubrica G08/G09 com imagens de laboratório | M |
| AUD-026 | QA gameplay/perf | ABERTO | — | regressão, input, saves, campanha sintética, frametime | G |
| AUD-027 | Operacionais | ABERTO | — | provas dos operacionais com dados sintéticos | M |
| AUD-028 | Requalificação | COBERTO | EV-013: histórico preservado, frágeis rebaixados (B11, D05) | — | — |
| AUD-029 | Piloto A | PARCIAL | EV-TEAM-SOFTWARE-V3 aprovado | repetir com caso novo | P |
| AUD-030 | Piloto B | ABERTO | — | fixture de jogo autorizada | G |
| AUD-031 | Piloto C | ABERTO | — | investigação de bloqueio com hipóteses | M |
| AUD-032 | Organização | PARCIAL | testes ORG em fixture | falhas intencionais observadas em execução real | M |
| AUD-033 | A/B/C/D | PARCIAL | EV-018 (4 braços locais) | braço "Codex sozinho" (gasta cota do Codex) | M |
| AUD-034 | Economia | ABERTO | métricas brutas de EV-018 | baseline e throughput/WIP | M |
| AUD-035 | Handoff real | PARCIAL | EV-023 Claude real | perna Codex/local com lease | M |
| AUD-036 | Deck físico | PARCIAL | EV-025 identidade + CPU | input, captura, frametimes e limpeza em fixture neutra | M |
| AUD-037 | Visual independente | PARCIAL | EV-024 | oráculo humano/objetivo em amostra real | M |
| AUD-038 | Certificação | PARCIAL | EV-022 pronto, aguarda dono | depende dos itens acima | — |
| AUD-039 | Liberação | ABERTO | — | fila de produto com 546 IDs (sem iniciar) | P |

## Placar
- COBERTO: 10 · PARCIAL: 18 · ABERTO: 11
- Abertos/parciais grandes (G): AUD-019, 021, 023, 024, 026, 030 — são o grosso do tempo.
