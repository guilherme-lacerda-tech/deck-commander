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
| AUD-004 | Continuidade | COBERTO | worker real morto no meio de tarefa retoma sem perda (`test_aud010_...`, 66b2c66); `test_org_014_017_021`, `test_emp_018` | suspensão do Windows não testada (equivale a pausa do processo) | — |
| AUD-005 | Matrizes | PARCIAL | testes nomeados `emp_0xx`/`org_0xx` | tabela requisito→implementação→teste→artefato gerada automaticamente | M |
| AUD-006 | Fila | COBERTO | `fila.json` 149 tarefas; bloqueios classificados por EV-004 | — | — |
| AUD-007 | Evidências | COBERTO | `AUD-007_evidencias.json`: 471 referências conferidas; 453 batem. As 18 divergentes são saídas da versão estática antiga com nome fixo (`EV-005/007/013/019.stdout.txt`), regravadas; o código atual põe data e hora no nome. EV-021 recalculou 117 artefatos | — | — |
| AUD-008 | Executor | COBERTO | `test_empresa_worker_patches` (fora do escopo, sem permissão, patch inválido); auditoria pega artefato adulterado | — | — |
| AUD-009 | QA independente | COBERTO | G02 `audit_assisted` com oráculo oculto e casos reservados; `test_org_001` | — | — |
| AUD-010 | Estado | COBERTO | **defeito achado e corrigido**: 2º worker devolvia a tarefa em execução do 1º. Agora `worker.lock` (instância única); teste com dois processos reais (66b2c66) | — | — |
| AUD-011 | Runtime | COBERTO | `dc/empresa_gates.py` (58f5390, 2146453); 10 gates concluídos | — | — |
| AUD-012 | Status | COBERTO | `AUD-016_012_causas_e_contadores.md`: 122 / 115 APTO_LAB / 7 NAO_APTO / profissional 0 / ALVO 0, todos derivados | profissional segue 0 até AUD-023 | — |
| AUD-013 | LAB V3 | COBERTO | 123 provas reconciliadas; 5 falhas por limite real | — | — |
| AUD-014 | G02 | COBERTO | G02 passou com candidato correto e defeituosos | — | — |
| AUD-015 | E09 | COBERTO | `AUD-015_e09_assimetrico.json`: mapas 7×3, 3×7, 9×2… — qwen2.5-coder:7b acertou `y*width + x` com limites | — | — |
| AUD-016 | B03/B06/B11/B12 | COBERTO | `AUD-016_012_causas_e_contadores.md` | — | — |
| AUD-017 | C01/C02 | PARCIAL | ambas requalificadas em caso inédito | prova de pesquisa/decisão (depende de AUD-019) | M |
| AUD-018 | Modelos | COBERTO | `AUD-018_modelos.json` + `AUD-018_medicao.json`: 7B = 4,2 GB VRAM, ~24 tok/s, 10–13 s de carga; 30B = 4,3 GB VRAM + ~15 GB RAM, 12–18 tok/s, ~39 s de carga; fallback = ordem dos modelos no reparo | — | — |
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
| AUD-029 | Piloto A | PARCIAL | EV-TEAM-SOFTWARE-V3 aprovado; `AUD-029_piloto_caso_novo.json` (3 rodadas, todas reprovadas na análise) | o contrato não diz que o campo `expected` é a *revisão esperada*; com os campos reordenados, os modelos põem o código HTTP nele. Reescrever a missão do caso e repetir | P |
| AUD-030 | Piloto B | ABERTO | — | fixture de jogo autorizada | G |
| AUD-031 | Piloto C | ABERTO | — | investigação de bloqueio com hipóteses | M |
| AUD-032 | Organização | PARCIAL | testes ORG em fixture | falhas intencionais observadas em execução real | M |
| AUD-033 | A/B/C/D | PARCIAL | EV-018 (4 braços locais) | braço "Codex sozinho" (gasta cota do Codex) | M |
| AUD-034 | Economia | ABERTO | métricas brutas de EV-018 | baseline e throughput/WIP | M |
| AUD-035 | Handoff real | PARCIAL | EV-023 Claude real | perna Codex/local com lease | M |
| AUD-036 | Deck físico | PARCIAL | EV-025 identidade + CPU | input, captura, frametimes e limpeza em fixture neutra | M |
| AUD-037 | Visual independente | PARCIAL | EV-024 | oráculo humano/objetivo em amostra real | M |
| AUD-038 | Certificação | PARCIAL | EV-022 pronto, aguarda dono | depende dos itens acima | — |
| AUD-039 | Liberação | COBERTO | `AUD-039_fila_produto.json`: 546 IDs AGUARDANDO_AUTORIZACAO, ordenados por prioridade (P0 147, P1 387); ~14 linhas com colunas deslocadas no CSV de origem | autorização do dono | — |

## Placar
- COBERTO: 18 · PARCIAL: 11 · ABERTO: 10 (atualizado 05/12 à tarde)
- Abertos/parciais grandes (G): AUD-019, 021, 023, 024, 026, 030 — são o grosso do tempo.
