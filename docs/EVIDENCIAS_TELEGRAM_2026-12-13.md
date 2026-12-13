# Telegram: validação com bots reais (13/12/2026)

Ambiente: Steam Deck (Commander em produção), sessão MTProto já existente (Telethon 1.46.0 no venv).
Nenhum código, token ou sessão nova; nenhum bot alterado; nada baixado dos bots.

## Sessão e cadastro
- `estado`: configurada e autenticada; arquivos de segredo com permissão 600.
- `descobrir` (sem listar conversas pessoais: só bots e canais com nome de console) encontrou 10 "Torrent Library":
  Xbox, Xbox 360, PSX, PSP, PS2, PS3, PS4, PS5, 3DS e NDS. Aprovadas em lote, com backup do `bibliotecas.json`
  feito antes. Todas com `aquisicao=False` (só descoberta).

## Pesquisa (real)
| Termo | Resultado |
|---|---|
| God of War | 11 fontes ok em ~11 s (lote); GoW PS2 (5 ofertas), GoW II PS2 (5), GoW PS4, Ascension/III/HD PS3, Chains of Olympus, Ghost of Sparta e Betrayal PSP, Ragnarok PS4 |
| God of War PSP | termo vira "God of War", só a PSP Library: Betrayal, Ghost of Sparta (4 ofertas), Chains of Olympus (3) |
| God of War PS2 | só a PS2 Library: God of War (5), God of War II (5), "God of War II, 2" (edição "2") |
| Mario | NDS com 5 páginas lidas (60 entradas distintas); 3DS, PS4, PS3, PS5, PSP |
| Crash Bandicoot + Ratchet + leitura da conversa, ao mesmo tempo | as duas pesquisas sem erro (a 2ª esperou a 1ª); a conversa respondeu "ocupado" e voltou sozinha |

## Conversa (real)
- Enviar `/cover194` ao PSP_libr_bot: ok; a ficha chegou com botões de página (callback).
- Tocar na página "2": o bot editou a mesma mensagem; a janela mostrou a versão nova marcada como editada.
- Links (MessageEntityTextUrl) chegam como links; texto preservado.

## Falhas achadas no protocolo real e corrigidas (commit b27f860)
1. 7 de 10 bots: `sqlite3.OperationalError: database is locked`, porque havia vários processos ao mesmo tempo na
   mesma sessão. Correção: trava entre processos e um lote `pesquisar_varias` (um cliente, todos os bots juntos).
2. "God of War PSP" ia como texto para todos os bots. Correção: a plataforma no fim do termo filtra as bibliotecas.
3. Listas paginadas (botões -1- 2 3 4, mesma mensagem editada): só a página 1. Correção: lê até 5 páginas.
4. NDS/3DS sem `[tamanho]` e com `/rate`: virava o jogo falso "rate - alterar a avaliação". Correção: o padrão
   aceita a variação, e as bibliotecas salvas com o padrão antigo passam a usar o atual.
5. Telethon 1.46 sem `KeyboardButtonUrl`: a leitura da conversa quebrava. Correção: tipo pelo nome, nas duas gerações.
6. Bots que editam a mensagem sem responder ao callback: o toque ficava preso no tempo-limite. Correção: o toque
   não espera mais que 4 s.

## O que não foi feito, e por quê
- Download pelos bots descobertos: são bibliotecas de jogos comerciais de terceiros. O Commander usa esses bots
  só para descoberta (pesquisa, ficha, ranking). A cadeia automática (arquivo → qBittorrent → instalação →
  destino) vale para fontes com autorização verificável: o catálogo verificado, o distribuidor próprio e as pastas e
  equipamentos do dono.
