# Continuidade — Empresa Virtual

## Sessão 03/12/2026

### Feito e provado

- E0: checkpoint preservado e patch aplicado em worktree isolado; backlog de
  produto continua bloqueado.
- E1/E2: implementado núcleo portátil `dc.empresa_virtual`, catálogo canônico,
  estado JSON, workspaces isolados, permissões, liderança exclusiva, handoff,
  roteamento, gate independente, reserva de recurso e Progress Guardian.
- E3 parcial: 122 perfis registrados (A 6, B 13, C 6, D 32, E 12, F 15, G 23,
  H 15). Probes individuais concluíram no laboratório: 122 `VALIDADO_LAB`,
  zero `VALIDADO_ALVO`.
- Interoperabilidade: adaptadores Codex, Claude Code e IA local usam a mesma
  fonte; handoff persistente local→Claude executado em fixture. Ollama respondeu
  por inferência local real.
- Testes atuais: `tests/test_empresa_virtual.py`, 9 aprovados.

### Adendo 03 — atualização

- Pilotos A/B/C possuem fixtures executadas. A comparação inicial do Piloto A
  não demonstrou superioridade organizacional: os dois runners locais falharam
  e a conclusão foi assistida; gates impediram aplicação incorreta.
- Reclassificar qualquer conclusão anterior sobre "empresa pronta" como
  prematura até ORG/COMP obrigatórios e auditoria independente terminarem.

### Não provado / pendente

- EMP-006 completo (patch gerado por IA local, teste e evidência), EMP-010–030
  e ciclo completo de certificação ainda exigem implementação/execução.
- Claude Code está instalado, mas a validação de sessão real está pendente de
  autenticação do proprietário; a compatibilidade dele é projetada, enquanto o
  formato de handoff foi testado.
- Nenhuma capacidade está `VALIDADO_ALVO`; Steam Deck e qualquer produto seguem
  fora de escopo até autorização explícita.

### Próximo passo concreto

Concluir somente os testes locais restantes da matriz e preparar auditoria
final. Claude Code real permanece BLOCKED porque `claude auth status` retornou
`loggedIn: false`; validação física continua fora do laboratório.

## Sessão 04/12/2026 (Claude) — fim da fila de provas iniciais

- Fila V3 terminou 23h41: 109 CONCLUIDA, 29 FALHOU, 11 BLOQUEADA (gates internos não implementados).
- Defeitos de harness corrigidos e reprovados com histórico: G02/auditoria (vetores nomeados), B11 (nome
  `dependency_met`), prompt de reparo com casos públicos nomeados (1a61b31; 23 reenfileiradas, várias passaram).
- Triagem das 29 falhas restantes: erro de lógica real dos modelos locais (copiam a expressão defeituosa,
  esquecem cláusulas explícitas do contrato, p.ex. D19 `x*stride+y`, F09 sem `scale*scale`, D05 sem alinhamento).
  Nenhum novo defeito de oráculo encontrado. Fraqueza de desenho anotada: só 3 vetores públicos por caso, o que
  permite ajuste aos exemplos (G19/H05 propõem `0` e falham só 1 privado).
- Decisão pendente do dono (trade-off): modelo maior / decompor tarefa / revisar perfis antes de EV-019.

### Retomada (05/12 ~09h30) — se a sessão parar por falta de crédito ou reinício
1. Conferir a fila (`tools/empresa/status_worker_lab.py --resumo`); se o worker não estiver vivo (heartbeat > 15 min), religar.
2. Rodada atual: 9 reenfileiradas (G02 cego, TEAM, B03, D05, D29, E02, E12, H04, H10), commit b517a16.
3. Próximo: triagem do que sobrar, depois os 11 gates internos (EV-004/005/007/013/018/019/021–025).
4. Codex: vigia de 48 h em scratchpad/vigia_codex.py (retoma a conversa 01a242dd quando a cota volta); se morreu, religar.
5. Worker auxiliar (PC antigo 16 GB, sessão "Worker auxiliar de inteligência artificial"): quando terminar o
   benchmark, decidir se assume provas de modelo pequeno ou testes/compilação. Não mexer na rede dele.
6. Windows Update pausado até 12/12. Deck: dono deve deixar na tomada (estava na bateria).
