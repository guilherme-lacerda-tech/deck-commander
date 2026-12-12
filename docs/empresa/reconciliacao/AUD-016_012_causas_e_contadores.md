# AUD-016 — causa específica por perfil (B03/B06/B11/B12)

| Perfil | Contrato (fixture sintética) | Resultado | Causa |
|---|---|---|---|
| B03 | colunas de grade: 0 se dimensões inválidas, senão máximo de cartões inteiros com espaçamento só entre cartões | FALHOU (13 de 94 privados errados) | Aritmética de cerca: o certo é `(largura + espaço) // (cartão + espaço)`. Isso vale com dimensões válidas (largura ≥ 0, cartão > 0, espaço ≥ 0). Os modelos erram essa fórmula ou a validação nas bordas: 13 privados errados na última tentativa. Limite real dos modelos locais; registrado sem afrouxar o oráculo. |
| B06 | bot: 1 se o chat é autorizado e, em ação destrutiva, há confirmação | APTO; requalificado em caso inédito (EV-013) | Falha anterior: precedência da confirmação. Corrigida pelo checklist de regras (passo 1 de 2). |
| B11 | despacho: 1 se enfileirado, não em execução e com dependência atendida | APTO na prova original; **FRÁGIL** na requalificação → NAO_APTO_LAB | O artefato aprovado (`dependency_met if queued and not running else 0`) devolve o valor do campo em vez de 1. Passa quando os campos valem só 0/1 e quebra com a ordem dos campos trocada e uma amostra nova. Acerto por coincidência, não pela regra. |
| B12 | integração só com versão ≥ mínima e capacidade anunciada | APTO; requalificado em caso inédito | Falha anterior: comparação estrita (`>`) no lugar de `>=`. Corrigida com públicos que mostram cada saída. |

D05 (fora do escopo AUD-016, mas no mesmo padrão): passou com `width in (1, 2, 4)` depois de liberada a pertinência literal; falhou no caso inédito. Também está FRÁGIL → NAO_APTO_LAB.

# AUD-012 — contadores

| Contador | Valor | De onde vem |
|---|---|---|
| Perfis únicos | 122 | `config/empresa/perfis.json` via `empresa_virtual.catalogo()` |
| Competência de laboratório (APTO_LAB) | 115 | EV-019: `result.json` com `passed` e hash, menos os frágeis do EV-013 |
| NAO_APTO_LAB | 7 | B03, D29, E02, E12, H10 (limite) + B11, D05 (frágeis) |
| SEM_PROVA | 0 | — |
| Competência profissional | 0 | depende do AUD-023 (casos profissionais); **não** é inferida das microprovas |
| VALIDADO_ALVO | 0 de perfis | EV-025 valida só o Deck como alvo (identidade e CPU), não um perfil |

Regra: os contadores são recalculados dos registros (`qualificacao_122`) e nunca digitados à mão.
