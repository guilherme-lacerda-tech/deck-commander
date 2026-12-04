# Matriz EMP — estado verificável

Legenda: **PASS-LAB** = fixture local executada; **PARCIAL** = controle existe,
mas a prova exigida pelo estatuto ainda falta; **PENDENTE** = não alegar prova.

| Teste | Estado | Evidência/limite |
| --- | --- | --- |
| EMP-001 | PASS-LAB | checkpoint e `git apply --check` isolado. |
| EMP-002 | PASS-LAB | backlog produto recusado. |
| EMP-003 | PENDENTE | monitor de cota simulada. |
| EMP-004 | PASS-LAB | 122 perfis/contratos. |
| EMP-005 | PASS-LAB | 122 probes individuais; somente LAB. |
| EMP-006 | PASS-LAB | Ollama propôs patch, fixture testada. |
| EMP-007 | PASS-LAB | runner determinístico local e handoff persistente. |
| EMP-008 | PASS-LAB | roteamento de domínio. |
| EMP-009 | PASS-LAB | autocertificação recusada. |
| EMP-010 | PASS-LAB | reprovação, correção e gate em fixture. |
| EMP-011 | PASS-LAB | fixture HTTP: POST, GET e rota 404 executados. |
| EMP-012 | PASS-LAB | Piloto B: controle, colisão, progressão e save fictício executados. |
| EMP-013 | BLOCKED | não há runner visual independente; não inventar avaliação estética. |
| EMP-014 | PASS-LAB | Piloto B mediu 1,58 M passos/s no Windows LAB; não é Deck. |
| EMP-015 | PARCIAL | liderança exclusiva; conflito de arquivo ainda falta. |
| EMP-016 | PASS-LAB | reserva exclusiva de recurso. |
| EMP-017 | PASS-LAB | grafo válido avança e ciclo é recusado. |
| EMP-018 | PASS-LAB | leitura persistida e retomada sem duplicação. |
| EMP-019 | PASS-LAB | retry limitado e falha terminal. |
| EMP-020 | PASS-LAB | guardian bloqueia repetição. |
| EMP-021 | PASS-LAB | gate/hash/publicação recusam estado inválido. |
| EMP-022 | PASS-LAB | path traversal e permissão negados. |
| EMP-023 | PASS-LAB | perfil operacional não escreve código. |
| EMP-024 | PARCIAL | pausa de produto persiste; teste de retorno de cota falta. |
| EMP-025 | PARCIAL | handoff persistente testado; sessão Claude real aguarda autenticação. |
| EMP-026 | PASS-LAB | decisão versionada recusa versão conflitante antiga. |
| EMP-027 | PASS-LAB | staging, hash e rollback. |
| EMP-028 | PASS-LAB | 122 LAB, zero ALVO. |
| EMP-029 | PARCIAL | preferência local demonstrada; relatório de custo consolidado falta. |
| EMP-030 | PARCIAL | checkpoint/pause provados; saúde completa antes/depois falta. |

Nenhum item PENDENTE ou PARCIAL pode compor a declaração
`EMPRESA_PRONTA_AGUARDANDO_PROPRIETARIO`.
