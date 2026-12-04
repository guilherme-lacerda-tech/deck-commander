# Independência de fornecedor de IA

## Regra permanente

Codex, Claude Code e IAs locais são adaptadores intercambiáveis, não partes do
núcleo da Empresa Virtual. A fonte canônica dos 122 perfis é
`config/empresa/perfis.json`; o núcleo `dc.empresa_virtual` armazena tarefas,
evidências, checkpoints, auditoria, pausa global e liderança em JSON portátil.
Nenhuma função exclusiva de fornecedor é requisito para roteamento, execução
local, qualidade, pausa ou recuperação.

## Transferência do Engenheiro-Chefe

Uma liderança possui token e lease persistente. Outra identidade é recusada
enquanto a lease estiver válida. A transferência exige o token da liderança
atual e registra evento auditável, preservando tarefas e evidências no mesmo
estado. Expiração permite recuperação explícita; não concede escrita dupla.

## Compatibilidade

| Adaptador | Situação |
| --- | --- |
| Codex | Compatibilidade projetada; teste de contrato local cobre o formato de entrada. |
| Claude Code | Compatibilidade projetada; teste de transferência Codex→Claude cobre estado e exclusão mútua, sem execução de binário Claude nesta máquina. |
| IA local | Testado no núcleo determinístico local; inferência Ollama é inventariada separadamente e não é dependência do orquestrador. |

Os adaptadores podem ser regenerados por `dc.empresa_virtual.adaptadores`.
O teste `tests/test_empresa_virtual.py` cobre catálogo, pausa, permissões,
isolamento de workspace e troca de responsabilidade. Isto não equivale a
certificação de fornecedor nem a validação no Steam Deck.

Cada perfil também recebe um probe determinístico individual (`EMP-005`) que
prova registro, despacho, evidência e handoff local. O probe só concede
`VALIDADO_LAB`; SDK ausente, dispositivo alvo ou qualidade de uma entrega real
nunca são inferidos como `VALIDADO_ALVO`.
