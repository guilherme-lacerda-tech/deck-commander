# Deck Commander: o sistema, o que foi feito e o que dá para melhorar (28/11/2026)

Documento para o dono ler e escolher melhorias. Linguagem simples. Tudo marcado como **testado de verdade**
foi conferido no aparelho real (Deck, RG505, Telegram); o resto está marcado.

## 1. Em uma tela

- **Baixar pelo nome no Telegram:** funciona de ponta a ponta.
  - Você manda "god", "god psp" ou "re4", vê a lista com "ℹ️ detalhes" e "⬇️ baixar" e toca.
  - O jogo baixa, é conferido, entra na biblioteca da Steam e abre.
  - **Testado de verdade:** 3 jogos livres abertos no Deck.
- **Descobrir jogos:** mande "PS2", "fps", "rpg psp" ou "terror" e vêm os mais bem avaliados, cada um com 🔎 para
  procurar onde baixar.
- **Ports nativos:** mande "ports" e vem a lista, com versão, Linux, se você tem o jogo e se já está no Deck.
  O bot avisa quando sai versão nova.
- **Segurança:**
  - Toda instalação no Deck faz backup antes, testa isolada e confere os saves depois. Em todas, os saves ficaram
    idênticos.
  - Achei e corrigi 4 falhas de segurança que tinham passado.
- **PC:** nenhuma automação abre janela; tudo roda por trás.
- **RG505:**
  - Internet consertada sem perder o bloqueio de anúncios.
  - Plataformas que faltavam importadas e pasta do PSP ligada.
  - Backup completo no PC.
  - Sincronização em andamento.

## 2. Como o sistema funciona hoje

| Peça | Onde roda | O que faz |
|---|---|---|
| **Bot do Telegram** | Deck | Busca, baixa, descobre, ports, avisos, comandos. Responde na hora: a manutenção roda separada. |
| **Busca** (`dc/busca.py`) | Deck | Procura em todas as plataformas ao mesmo tempo: sua biblioteca, catálogo verificado, Deck da família, Internet Archive, Prowlarr. Diz quando uma fonte falha. |
| **Descobrir** (`dc/descobrir.py`) | Deck | Notas do Metacritic pelo Wikidata, sem chave. Usa a nota da plataforma pedida; marca "geral" e "sem nota". |
| **Ports nativos** (`dc/ports_nativos.py`) | Deck | 14 ports acompanhados no GitHub (pelas páginas públicas, sem limite de consulta). |
| **Downloads** | Deck | qBittorrent (torrents) e catálogo verificado por SHA-256 (download direto com retomada). |
| **Biblioteca** | Deck | Coloca os jogos na Steam com capa e abas por console (TabMaster). Respeita EmuDeck e não duplica. |
| **Tradução** | PC + Deck | Primeiro procura tradução de fãs; se não houver, a IA traduz uma cópia (o original fica). |
| **Saves** | Deck + nuvem | Backup na nuvem (agora inclui Switch e o port do Bananza), histórico de save states, sincronização com o PC. |
| **Atualização** | Deck | Confere 1 vez por dia; testa a versão nova isolada no próprio Deck antes de trocar; `/voltar` desfaz. |
| **Plugin do Decky** | Deck | Painel no modo de jogo (emuladores, ports, conquistas, atualização). |
| **Bot do RG505** | PC (escondido) | Envia jogos ao RG505 por ADB, sincroniza do Deck, torrents próprios. Ainda fora do projeto principal. |
| **Túnel da IA** | PC (escondido) | Liga a IA do PC ao Deck para traduzir. |

## 3. O que foi feito hoje (28/11)

### Retomada e segurança
- Juntei a versão do Codex com a do GitHub e salvei o relatório de retomada no repositório.
- Corrigi 4 falhas de segurança:
  - **Instalador:** ainda testava direto no Deck, a mesma falha que quebrou o DMC3. Agora testa isolado.
  - **Atualizador:** oferecia "versão nova" que era mais velha.
  - **Teste instável:** um teste falhava só no Deck, porque o Python 3.14 do Deck usa o relógio de outro jeito.
  - **Plugin do Decky:** a pasta tinha dono errado e travava a atualização.
- Criei o checkpoint do Deck (`tools/checkpoint_deck.sh`): backup e conferência dos saves com hash antes e depois de
  cada instalação.

### Busca e downloads
- **Prowlarr lento:** o Internet Archive atrasa de propósito quem se apresenta como Prowlarr (85 s, contra 1 s
  direto). Agora a busca vai direto na fonte.
- **Busca em todas as plataformas:** com filtro, abreviações e erro de digitação.
- **Resultados:** o que você já tem fica separado; pacote com vários jogos pede confirmação.
- **Plataforma pelo "assunto" do item:** o Ghost of Sparta passou a aparecer como PSP.
- **Botões:** "ℹ️" e "⬇️" na mesma linha. Tocar duas vezes não baixa duas vezes, e botão de lista antiga não vale.
- **Bot rápido:** os botões respondem na hora, porque a manutenção roda numa thread separada.
- **Teclado preso:** sumiu o teclado "Sim/Não" que ficava fixo no Telegram.

### Novidades
- Descobrir jogos ("PS2", "fps"…).
- Plataforma "ports".
- O Lichii novo (pasta `lichii`) é reconhecido.
- O backup na nuvem passou a incluir os saves de Switch e os do port do Bananza.
- A trava presa do backup na nuvem se destrava sozinha.

### PC e RG505
- **PC:** o qBittorrent do RG505 fica na bandeja; o bot do RG505 e o túnel da IA rodam sem janela.
- **RG505:**
  - Backup.
  - DNS consertado: o AdGuard continua ativo.
  - 5 plataformas importadas no Daijishō e pasta do PSP ligada.
  - Desfiz a pasta com nome de ISO, que travava o Daijishō.

## 4. Validado de verdade × só em teste

| Item | Situação |
|---|---|
| Baixar pelo nome até abrir o jogo | **Testado de verdade** (Super Tilt Bro, Anguna, ASCII WAR no Deck) |
| Busca "god psp", filtros, toque duplo, lista vencida | **Testado de verdade** no Telegram |
| "PS2" / "fps" (descobrir) | **Testado de verdade** no Deck com o Wikidata (sem enviar ao Telegram) |
| "ports" | **Testado de verdade** no Telegram |
| Saves preservados nas instalações | **Testado de verdade** (35 arquivos, hash idêntico, 7 instalações) |
| Atualização automática | Testada na VM em 16/11; no Deck, só a recusa de rebaixamento (teste automático) |
| RG505 com todos os jogos no Daijishō | **Em andamento** |
| Tradução depois de baixar | Código pronto; não testado com jogo baixado hoje |

## 5. O que falta (honesto)

1. **RG505:**
   - terminar a sincronização e ligar 3DS, GameCube e Master System;
   - atualizar os emuladores (AetherSX2, Citra, Dolphin MMJR e PPSSPP, de 2024);
   - instalar o RetroArch;
   - trazer o bot do RG505 para o projeto, para ele virar destino do bot principal.
2. **DMC3:** engasgos na luta com o Vergil e os saves L4/R4/L5 (histórico de 10).
3. **Bananza (port):** sombras quadriculadas e painel de dica vazio. Saiu a v0.5.4 hoje (o Deck está na 0.5.3).
4. **Aviso de versão nova dos emuladores** (foi assim que o Lichii ficou parado na build 83).
5. **Matriz de requisitos:** conferir os 529 itens; só depois disso dá para falar em percentual.
6. **Resto do documento original:** HomeLab no seu servidor, streaming para a TV, Modo Família, cheats, fontes
   Unity, detonados, conquistas, música.

## 6. Ideias de melhoria (escolha as que quiser)

| # | Ideia | Por que ajuda | Esforço |
|---|---|---|---|
| 1 | **"Atualizar" o port do Bananza pelo bot** (botão quando sai versão nova) | Você não fica preso em versão velha | Médio |
| 2 | **Enviar para o RG505 pelo bot principal** (botão "⬇️ RG505") | Um bot só para tudo | Médio |
| 3 | **Notas também da comunidade** (ex.: ranking de emulação/desempenho no Deck) | A lista "melhores" diria também se roda bem no Deck | Médio |
| 4 | **Descobrir em PT-BR**: "melhores ps2 traduzidos" | Junta nota + tradução de fã existente | Médio |
| 5 | **"Parecidos com…"** (jogos do mesmo gênero e plataforma de um que você gostou) | Descobrir sem saber o nome | Baixo |
| 6 | **Painel do Decky com a busca** (sem celular) | Baixar direto no modo de jogo | Alto |
| 7 | **Resumo semanal no Telegram** (o que baixou, horas jogadas, saves na nuvem, ports novos) | Visão rápida da semana | Baixo |
| 8 | **Aviso de espaço**: antes de baixar um pacote grande, diz se cabe | Evita encher o Deck | Baixo |
| 9 | **Fila com prioridade** (escolher o que baixa primeiro) | Pacote grande não segura jogo pequeno | Baixo |
| 10 | **Backup dos saves do RG505 na nuvem** | Hoje só o Deck vai para a nuvem | Médio |

## 7. Onde estão as coisas

- **Código:** `C:/dev/dc-consolida`, branch `consolida/2026-11-28`, publicado no GitHub (`main`).
- **Estado para continuar:** `docs/execution/EXECUTION_STATE.json` e `docs/execution/RELATORIO_REASSUNCAO_2026-11-28.md`.
- **Backups:**
  - Deck: `~/.local/state/deck-commander/code-checkpoints/`.
  - RG505: `D:\Backups\RG505\2026-11-28`.
- **Lançadores escondidos do PC:** `C:\dev\pc-inicio`.
