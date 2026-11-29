# Commander Play — arquitetura, estado e matriz (pedido do dono, 29/11/2026)

O pedido ("Deck Commander — evolução da experiência Netflix dos jogos", 40 seções) foi recebido em 29/11/2026 sobre
a vitrine "Explorar" que já existia no painel do Decky. Ele não recomeça nada: o Commander Play é a **vitrine** do que
o projeto já tem (biblioteca universal, estados, descoberta no Wikidata, busca e downloads do bot, cópia RG505↔Deck,
transferência do PC, streaming do PC, traduções, saves).

## Decisão de arquitetura (TD-PLAY-1)

| Opção | Por que não / por que sim |
|---|---|
| Painel do Decky (Quick Access, ~310 px) | Fica como atalho rápido ("Explorar"); não comporta destaque, carrosséis e página de jogo em tela cheia. |
| Rota em tela cheia dentro do Steam (Decky routerHook) | Só abre pelo menu do Decky, não pela biblioteca como um jogo; não serve para PC/TV/celular. |
| App nativo (Qt/GTK) no Deck | Outro frontend para manter; nada reaproveitado no celular, PC ou TV. |
| **App web servido pela Commander API + atalho na Steam** | **Escolhida.** Um frontend só (dc/play/: HTML/CSS/JS sem build) para Deck, PC, TV e, depois, o app do celular (WebView ou a mesma API). No Deck abre pela biblioteca como um jogo: atalho "Commander Play" → Firefox em quiosque, perfil próprio (não mexe no Firefox do dono), Gaming Mode, controle pela Gamepad API e setas. |

Segurança: a API continua só em 127.0.0.1 e no IP do Tailscale. O próprio Deck entra por 127.0.0.1 + cabeçalho
`X-DC-Local` (um site externo não consegue mandar esse cabeçalho sem CORS, que a API não responde); os outros aparelhos
usam o token de pareamento. Capas/fundos são servidos sem token (metadado público, só dentro da sua rede).

Arquivos: `dc/play.py` (composição), `dc/play/` (frontend), rotas `/play/` e `/v1/play/*` em `dc/api.py`, atalho e
lançador em `play.instalar_atalho` (refeito a cada atualização por `dc.atualizar depois`).

## Evidência real (29/11/2026)

- Atalho "Commander Play" criado na Steam pelo plugin (AppID 4207749465); aberto pelo `steam://rungameid` em Gaming
  Mode: Firefox em quiosque, tela cheia 1280×800 (captura pelo gamescope).
- Navegação no aparelho: ↓ → → A abriu a página de Call of Duty Black Ops com o foco em "Continuar"; B volta ao mesmo
  cartão (conferido no navegador pelo túnel).
- Home real: destaque DMC3 com fundo e sinopse da Wikipédia; Continue jogando com capas; Recomendados pelo perfil.
- Jogos de teste arquivados não aparecem; ficha técnica do Wikidata com nomes (inclusive os só em "mul").

## Matriz por seção do pedido

Status: FEITO (implementado e conferido no Deck) · PARCIAL · BASE (o motor existe no projeto; falta tela no Play) ·
PENDENTE · BLOQUEADO (depende de algo externo).

| § | Tema | Status | Onde / o que falta |
|---|---|---|---|
| 1 | Visão (antes/durante/depois) | PARCIAL | Antes de jogar: feito. Durante: Decky já tem (detonado, cheats, saves, qualidade). Depois: avaliação feita; diário/retrospectiva pendentes |
| 2 | Aproveitar o existente | FEITO | play.py só compõe módulos existentes; nenhum banco novo |
| 3 | Abrir pela Steam, Gaming Mode, controle | FEITO | Atalho + quiosque + Gamepad API; foco volta ao cartão. Falta: confirmar o mapeamento do controle físico (Steam Input "Gamepad") e voltar ao Play ao fechar um jogo (o Firefox fica aberto atrás; conferir) |
| 4 | Home dinâmica | FEITO | Destaque + fileiras que mudam por dia, histórico, lista e perfil |
| 5 | Categorias inteligentes | PARCIAL | Feitas (29/11 também por gênero: porradaria e espadas, história, terror, relaxar): continue jogando, minha lista, recomendados, porque você jogou, nos seus aparelhos, nunca abertos, esquecidos, em português, melhores do console, jogue sem baixar (PC), zerados. Pendentes: as que dependem de DNA/duração (lineares, curtos, fim de semana, poucos puzzles…), coleções por linguagem natural |
| 6 | Catálogo completo, separado de arquivos | PARCIAL | Catálogo = biblioteca universal + catálogo-extra + descoberta Wikidata; adicionar à lista nunca baixa. Falta paginação do catálogo grande e filtros por disponibilidade |
| 7 | Página do jogo | PARCIAL | Capa, fundo, sinopse PT, ano, dev, publicadora, franquia, gêneros, plataformas, modos, onde está, estado, avaliação. Pendentes: duração (fonte autorizada), trailers, capturas, edições, desempenho medido, horas |
| 8 | Ações | PARCIAL | Jogar/Continuar, streaming (jogos do PC), baixar do RG505/PC, onde baixar, instalar no RG505, lista/estados, favoritar, avaliar. Pendentes: escolher edição/dispositivo, traduzir, liberar espaço, saves, detonado, franquia |
| 9 | Emulação/nativo/streaming | PARCIAL | Jogos do PC já abrem por streaming (dc/pc_remoto: acorda e espera o Sunshine). Falta o seletor "como jogar" por jogo |
| 10 | Biblioteca universal sem espelhar | FEITO | "Baixar em…" por aparelho (Deck, RG505, celular, PC), vários destinos, só caminhos reais; "onde roda" (Só Steam Deck, RG505*, Celular*) |
| 11 | Minha lista | PARCIAL | Estados novos (próximo, quero de novo, sem interesse, arquivado) + aba Minha lista. Pendentes: ordenar prioridades, listas próprias |
| 12 | Avaliações | FEITO (registro) | Não gostei/Gostei/Adorei + motivos dos dois lados, editável; sem interesse ≠ não gostei. Uso nas recomendações: §15 |
| 13 | DNA dos jogos | PARCIAL | Camada 1 (Wikidata: gêneros/modos/ano/franquia) e camada 2 (estimativa da IA local do PC, qwen2.5:7b: combate, espadas, chefes, linearidade, exploração, puzzles, história, dificuldade, terror, duração, confiança), marcada como estimativa; a IA do PC espera com a GPU ocupada. Falta: revisar a confiança (a IA tende a dizer "alta") |
| 14 | Perfil gamer | FEITO | Aba Perfil: o que foi aprendido (preferências iniciais + avaliações + motivos), ajuste à mão, voltar ao aprendido, nível de descoberta |
| 15 | Recomendações explicadas | PARCIAL | Ordenadas pela afinidade com o perfil ("Combina: combate intenso, espadas"), parte fora do habitual conforme o nível de descoberta. Falta: aprender com recomendações ignoradas |
| 16 | Descoberta rápida (Tinder) | FEITO | Aba Descobrir: um jogo por vez, quero/talvez/sem interesse/ver mais/desfazer, Y e X no controle; nada baixa |
| 17 | O que jogar agora? | FEITO | Aba Agora?: tempo + intenção; só instalado/streaming; motivo em cada sugestão. Falta: bateria e rede no cálculo |
| 18 | Franquias e maratonas | PARCIAL | Página do jogo mostra a franquia em ordem de lançamento e os parecidos. Falta: página própria da franquia e maratona |
| 19 | Comparador de edições | BASE | descobrir.versoes existe; falta tela |
| 20 | Commander Premiere (radar) | BASE | Radares de tradução, ports e desejos existem e avisam no Telegram; falta a área no Play |
| 21 | Trailers | PENDENTE | Precisa de fonte autorizada (ex.: vídeos oficiais da Steam para jogos de PC); autoplay desligável |
| 22 | Sem spoilers | PENDENTE | |
| 23 | Vale meu tempo? | PENDENTE | Depende de DNA e duração |
| 24 | Experimentar por streaming | BASE | Streaming do PC existe; falta o fluxo na página |
| 25 | Controle das recomendações | PARCIAL | Sem interesse esconde (desfazível na página); falta "mais/menos disso" |
| 26 | Museu dos consoles | BASE | descobrir.melhores por console/gênero; falta filtro de ano/época |
| 27 | Diário e retrospectiva | BASE | dc/diario.py e resumo semanal existem; falta a tela |
| 28 | Desafios | PENDENTE | |
| 29 | Família | BASE | Modo Família existe; falta integração no Play |
| 30 | Companheiro durante o jogo | FEITO (Decky) | O painel do Decky faz esse papel no Deck |
| 31 | Recapitulação | PENDENTE | Só com dados reais (última sessão, save) |
| 32 | Vários aparelhos | PARCIAL | Celular: aba Play no app (mesmo frontend), Baixar no celular (testado de verdade: Sonic, hash igual), streaming do PC; Wi-Fi/Tailscale do POCO acertados |
| 33 | Desempenho | PARCIAL | Medido: Descobrir 9,4 s → 0,03 s; página do jogo 4,4 s → 0,1 s (abre com o que está no Deck e completa depois); fichas e descoberta aquecidas em segundo plano; pré-carga no foco e das próximas cartas. Falta: medir no celular pelo Tailscale |
| 34 | Game Passport | PARCIAL | estados-jogos.json concentra lista/estado/avaliação; ficha em cache |
| 35 | IA com propósito | PENDENTE | IA local (Ollama no Deck) para DNA/linguagem natural, sempre opcional |
| 36 | Segurança | FEITO (regras) | Nada baixa por lista; cópias conferidas por hash; API local/Tailscale |
| 37 | Priorização | — | Fase 1 quase toda feita; próximos: §3 controle físico + retorno, §5/§13 DNA, §16, §17, §18 |
| 38 | Critérios de aceite | PARCIAL | 1–7, 10–13 e 15 conferidos; 8–9 por teste automático; 14/16–20 dependem do seletor de dispositivo/streaming e do celular |
| 39 | Autonomia | — | Este documento + MASTER_REQUIREMENTS (linhas CP-*) |
| 40 | Objetivo final | — | |
