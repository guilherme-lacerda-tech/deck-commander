# Product

<!-- impeccable:product-schema 1 -->

Escrito sem entrevista (29/11/2026): o dono pediu para seguir sem aprovações. Tudo abaixo vem do repositório e das
mensagens dele; o que é inferido está marcado "(inferido)".

## Platform

web

## Users

O dono (um jogador no Brasil) e, depois, o irmão dele. Usam o Steam Deck no Gaming Mode, segurando o aparelho, com o
controle (direcional, A/B, gatilhos), muitas vezes no meio de uma partida, abrindo o menu de acesso rápido (botão "…")
por alguns segundos. Fora do Deck, usam o bot do Telegram no celular.

## Product Purpose

Deck Commander transforma o Steam Deck numa central de jogos: buscar e baixar jogos autorizados pelo nome, traduzir
para português, organizar a biblioteca de vários aparelhos (Deck, RG505, PC, celular), proteger saves e ajustar
desempenho sozinho. Sucesso no painel: achar e fazer a coisa certa em poucos toques, sem sair do jogo e sem ler texto.

## Positioning

Uma única central para todos os aparelhos de jogo do dono, que faz o trabalho chato sozinha (tradução, saves,
atualizações, desempenho) e explica o que fez em português simples.

## Operating Context

O painel vive no Quick Access Menu do Steam: coluna estreita (cerca de 310 px úteis), tema escuro do Steam, navegação
por controle e foco do Steam, componentes do Decky (@decky/ui). Durante um jogo, o que interessa é o jogo aberto; fora
dele, a gestão geral. O bot do Telegram e o app Android usam as mesmas funções (Commander API).

## Capabilities and Constraints

- Frontend em JS puro sem build (React do Steam via SP_REACT), componentes DFL; nada de fontes ou CSS externos.
- Tudo em português do Brasil, linguagem simples, sem jargão.
- Nenhuma ação apresentada como funcional sem estar implementada.

## Brand Commitments

- Sem "cara de IA": nada de emojis, textos longos explicativos ou enfeites (pedido do dono, 28/11/2026).
- Parecer nativo do Steam Deck e bonito (pedido do dono, 28–29/11/2026).

## Evidence on Hand

Dados reais do Deck do dono: downloads, espaço, bateria, jogos, aparelhos, desempenho medido por jogo. Não existem
capas próprias do projeto além da arte da biblioteca do Steam (SteamGridDB) já usada nos atalhos.

## Product Principles

1. O jogo em andamento vem primeiro: o painel não atrapalha a partida.
2. Um toque leva à ação; explicação só quando o usuário pede.
3. Dizer a verdade: estado real, nada inventado.
4. Mesmo comportamento em Deck, Telegram e celular.
