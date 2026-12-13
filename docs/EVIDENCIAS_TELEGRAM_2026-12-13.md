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

---

# Tarde de 13/12: download real, NSW, sessão persistente e pesquisa

## Download real ponta a ponta (conteúdo autorizado; commit da6c1cf, publicado 3495d20)
Fonte autorizada: o **próprio bot do Commander** passou a distribuir o acervo autorizado (homebrew com licença
verificada do catálogo `CD.autorizados`) com `/acervo`, `/distribuir` (torrent v1 com *web seed* BEP19 apontando
para a URL oficial) e `/distribuirarq` (o arquivo, ≤ 49 MB). Não criei bot nem canal novo. Os bots de terceiros
continuam só como descoberta.

| Passo | Blocktrap (torrent) | Bridge Racer (arquivo direto) |
|---|---|---|
| pesquisa real no Telegram | `Airball` e `Blocktrap` → ofertas `acervo-torrent`/`acervo-arquivo` | idem |
| pedido ao bot e recebimento | `.torrent` validado (v1, um arquivo, nome/tamanho) | documento com SHA-256 do item conferido |
| qBittorrent | tag `dc-telegram-verificado`, baixou pelo web seed, stalledUP | não se aplica |
| plataforma e biblioteca | GBA, `rom_instalada` ok | GBA, `rom_instalada` ok |
| destino | Deck, op `b59923770f32`, ~2 min | **PC**, op `fc5386d4554f` |
| entrega | `/home/deck/Emulation/roms/gba/Blocktrap/` | `D:\Nova pasta\Jogos\Deck Commander\Bridge Racer.gba` |

SHA-256 do Bridge Racer no Deck e no PC: `1b0eacfc…d681` (iguais). A entrega ao PC usa a camada compartilhada
(API do agente de arquivos, a mesma do Bloodborne do Codex); a fila antiga `dc/transferir` estava desativada e
apontava para `C:\dev\deck-commander`.

## Bot NSW (11º bot)
- Causa: o título "NSW Torrent Library" não era reconhecido como Switch (a abreviação "NSW" não existia), então caía
  em "outras" na descoberta. Corrigido com `ABREVIACOES` (commit 8b4d52b).
- Cadastrado no Deck em 13/12 15:45 (`Switch_library_bot`, id `8c5ff9459a`, backup `bibliotecas.json.antes-nsw-*`).
- O formato real é diferente ("Tamanho: 2.66 GB" e "Download: /download411 /cover411" em linhas próprias;
  "Torrents encontrados para você: 13"). Antes do ajuste: 0 itens; ajuste no commit ef2c0e9, com teste usando o
  texto real. Tag `[🇧🇷MOD]` vira idioma "Português (BR)" com `traducao_fas`.
- `NSWTL.INFO` (`little_bastrd_bot`) aparece na descoberta, mas não é biblioteca de pesquisa; ficou de fora.
- A arquitetura não tem limite de bots: qualquer conversa cadastrada entra na pesquisa.

## Sessão persistente (commit c931839, publicado 02d5141)
Medição real no Deck (PSP_libr_bot, ler 20 mensagens):

| | antes (processo por operação) | depois (serviço) |
|---|---|---|
| primeira operação | 1,43–1,85 s | 1,57 s (sobe o serviço) |
| seguintes | 1,43–1,85 s | **0,17 s** |
| conversa durante uma pesquisa em 12 fontes | "ocupado" | **0,16–0,17 s, sem "ocupado"** |

O serviço usa um socket Unix (0600) e segura a trava da sessão. Sai depois de 15 min ocioso ou quando o código muda.
A autenticação continua no processo dedicado.

## Pesquisa unificada (commit 25dd360, publicado d7bd4ab)
- Progressiva: cada fonte aparece quando responde; a pesquisa pode ser cancelada; as fontes que faltam aparecem como "Consultando X…".
- Nada é omitido em silêncio: a fonte informa o total anunciado e quantas páginas existem. As páginas seguintes vêm
  sob demanda ("Carregar mais de NDS Library (60 de 142)"), entram no cache e não repetem a consulta.
- Região, idiomas, versão e demo são lidos do próprio título, com facetas e filtros. Ofertas repetidas são removidas
  (contadas em "duplicadas"). Dentro de cada jogo, as autorizadas vêm primeiro.
- Cache: até 2 h é usado direto; de 2 a 6 h aparece na hora e se renova em segundo plano. Há intervalo mínimo de
  3 s por bot. FloodWait devolve `espera_s`.

## APK
Fonte `mobile/` 0.6.1 (versionCode 10) = `app-release.apk` compilado = APK servido em `/app/commander.apk`
(SHA-256 `0dc4652b…c259`, 20.932.743 bytes, assinatura v2/v3 presente). A instalação por cima no celular e no
RG505 é física.

## Validação real da pesquisa e falhas achadas (13/12, 15:55–16:20)
| Achado no Deck | Causa | Correção |
|---|---|---|
| Cancelar levava 38 s | o cancelamento só era visto quando outra fonte respondia | espera em fatias de 0,5 s (a0c76d7): 0,3 s medido |
| Total do NSW vazio | cadastro guardou o padrão antigo de "total" | padrões antigos migrados na leitura (a0c76d7) |
| 11 de 13 fontes estouravam 60 s logo após publicar | o systemd encerra o serviço junto com a API; o socket ficava, o cliente achava que o serviço existia e caía no processo dedicado, uma pesquisa por vez | o cliente testa se o socket atende e sobe o serviço uma vez só (dbf14b8, 42e22e7) |

Depois das correções (publicado e8cb061), no mesmo cenário (socket morto logo após publicar): "Kirby" sem cache,
**13/13 fontes em 17,0 s**. Progressiva "Mega Man": 1º jogo em 9,0 s, 10 fontes em 13,2 s, a última em 23,7 s,
sem falhas; facetas EUA 11 / Europa 9 / Japão 1. "Pokemon" no NDS: 90 de 109 (página 5 de 7) e "Carregar mais"
trouxe as 19 restantes em 28,8 s.
