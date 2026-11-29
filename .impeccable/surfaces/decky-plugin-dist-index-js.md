---
version: 1
slug: "decky-plugin-dist-index-js"
primary_target: "decky-plugin/dist/index.js"
related_targets: []
---

# Painel Deck Commander (Quick Access Menu)

Modo: Operate. Superfície dentro do mundo visual do Steam Deck (QAM), que é herdado, não substituído.
Público e tarefa: o dono, segurando o Deck, muitas vezes no meio de uma partida, abre o "…" por segundos para ver o que
está acontecendo e agir com o controle. Restrições: coluna ~310 px, componentes DFL/foco do Steam, JS sem build,
português simples, nada de emoji nem texto explicativo longo, nada apresentado como funcional sem estar.
Rodada sem o dono (ele pediu para seguir sem aprovações em 29/11/2026): estrutura sorteada adotada.

## Direction contract

THESIS: a tela inicial é o que está acontecendo agora, não um menu. Recusa o padrão "status + lista longa de botões
altos com subtítulo" da categoria.

OWN-WORLD: o próprio Steam: fundo do QAM, texto #dcdedf, apoio #8b929a, azul Steam #1a9fff só para progresso e foco,
âmbar #d8a03a para atenção, verde #5ba32b para concluído. Ícones SVG desenhados à mão, traço 1.6 px, 20 px, mesma
geometria. Foco do controle = placa clara invertida, como os botões do próprio Steam.

STORY: abre, vê de relance o jogo aberto e o que está rodando (download, tradução, alerta, última partida), age na
linha certa; ferramentas ficam a um toque numa grade.

FIRST VIEWPORT: topo = jogo aberto (título e atalhos em ícones) ou, sem jogo, linha de aparelhos; meio = lista
"Agora" com uma linha por evento (ícone, título, detalhe, valor à direita; download com barra fina); embaixo começa
a grade 2 colunas "Ferramentas" (ícone + nome curto).

FORM: estrutura 6 de 7 (feed de atividade como início), seed: none (unavailable)

Signature: linhas de evento com o valor alinhado à direita em algarismos tabulares e barra de progresso de 2 px colada
na base da linha.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
