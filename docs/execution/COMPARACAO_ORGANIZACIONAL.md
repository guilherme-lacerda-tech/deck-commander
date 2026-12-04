# Comparação organizacional — amostra Piloto A v1

## Protocolo fixado antes da conclusão

Objetivo: corrigir a regressão de persistência da fixture `piloto-a`, sem
alterar testes ou oráculo. Critério: preservar os dois itens após concluir o
segundo. Oráculo reservado: `oraculo_reservado.py`. Orçamento: até duas
tentativas de modelo local; ambiente Windows LAB; não usar código do produto.

| Condição | Resultado observável | Tempo | Estado |
| --- | --- | --- | --- |
| A — Codex único | Não executada isoladamente nesta amostra; Codex participou somente da intervenção assistida posterior. | N/D | NOT_RUN |
| B — local generalista | `qwen2.5-coder:7b` propôs patch incompatível com a fixture. | 12,5 s | FAIL |
| C — equipe local | Segundo runner local não retornou proposta utilizável dentro do limite. | 30 s | FAIL/TIMEOUT |
| D — empresa completa | Gate rejeitou as duas propostas; intervenção assistida aplicou a alteração mínima; público + reservado passaram. | testes: 0,06 s | PASS_ASSISTED |

## Conclusão limitada

Não há amostra suficiente nem condição A isolada para alegar que a empresa é
superior a uma IA única. A evidência prova que os gates impediram uma correção
incompatível e que a empresa só concluiu esta fixture com intervenção assistida.
Para tarefas simples, o roteamento deve preferir ferramenta determinística ou
um agente único com revisão, evitando cadeia de modelos sem valor demonstrado.
