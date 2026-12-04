# FILA PARA O CODEX — Deck Commander (atualizada 29/11/2026, 19h)

Leia TUDO antes de começar. Faça UM item por vez, na ordem. Ao terminar cada item: rode os testes, faça commit e
marque o item como FEITO aqui (com a data). Se travar, escreva o motivo aqui e passe para o próximo.

## Regras que não podem ser quebradas

1. Repositório: `C:\dev\dc-consolida`. Commit e push SEMPRE assim: `git push origin HEAD:main`
   (o branch local se chama consolida/2026-11-28; `git push` sozinho cria branch errado no GitHub).
2. Antes de cada commit: `python -m pytest -q -p no:cacheprovider` com **0 failed**. Leia a ÚLTIMA linha.
   Todo bug corrigido ganha um teste de regressão NO MESMO commit.
3. Implantar no Deck só com: `python tools/implantar.py deck@<tailscale-do-aparelho>` (ele recusa se houver jogo aberto,
   mudança sem commit ou teste falhando — NÃO contorne). Termina com `REVISAO: 16/16 ok`.
4. Nunca: baixar ROM/BIOS/chaves/firmware da internet; executar .exe/.rar/.zip baixado de origem desconhecida;
   `pkill -f` dentro de ssh (mata a própria sessão — use `pgrep` e `kill <pid>`); `git push --force`; apagar arquivo do
   dono (use a quarentena: `dc/quarantine.py`); pôr IP real no código (use 192.0.2.x nos testes); digitar senha/PIN.
5. Tudo que o dono lê é em português simples. Arquivos .ps1 com acento precisam de BOM UTF-8.
6. Edição de código: NÃO use heredoc do bash com `\n`, `\d`, aspas ou crase dentro (já quebrou várias vezes). Escreva
   um script .py num arquivo e rode, ou use edição direta do arquivo. Depois de editar Python: `python -m ruff check <arquivo>`.
7. Acesso: Deck `ssh -i ~/.ssh/deck_commander_ed25519 deck@<tailscale-do-aparelho>` · RG505 `adb -s <tailscale-do-aparelho>:5555`
   · POCO pelo cabo `adb -s 857999BQNJSG8HT8` (ou pelo Tailscale, se `adb tcpip 5555` ainda valer).
   O roteador isola os aparelhos: entre PC, Deck, RG505 e POCO só funciona pelo Tailscale (lento, ~1,6 MB/s).
8. Mapa do código: `dc/` (Deck), `dc/play.py` + `dc/play/` (Commander Play), `dc/api.py` (API), `tools/pc/` (PC),
   `mobile/` (app Android). Estado e pendências do dono: `docs/PENDENCIAS_DO_DONO.md`.
   Commander Play: `docs/execution/COMMANDER_PLAY.md` (matriz das 40 seções).

## ✅ FEITO pelo Claude 30/11 00h: SAVES DE CARTUCHO ENTRE DECK E RG505 — NÃO refaça; vá direto ao NATIVE ENGINE
`dc/saves_cartucho.py` + `tests/test_saves_cartucho.py`, ligado no Deck (simulação real: 4 saves, 1 a copiar, 0 conflitos).
Se quiser melhorar: NES/SNES do RG505 (qual emulador grava onde) — só depois do Native Engine N-A..N-D.
### (especificação original, já cumprida)
Objetivo do dono: jogar GBA/SNES/NES (e GB, GBC, Mega Drive, Master System) no Deck, parar, pegar o RG505 e
continuar do mesmo ponto — e o contrário. Igual à nuvem da Steam, sem ele fazer nada.

**O que já existe (não refazer):** `dc/saves_continuo.py` faz isso para PSP, PS1 e PS2 (tabelas `DECK`/`RG`/`NOMES`,
`decidir()` por impressão digital com "base", conflito nunca sobrescreve, cópia de segurança antes de escrever,
não escreve com jogo aberto, escrita no RG505 é um PEDIDO que o agente do PC cumpre). O lado do RG505 vem do pacote
de saves que `tools/pc/rg505_agente.py` já manda (inclui `.sav`/`.srm` ao lado das ROMs; `dc/saves_rg505.py`).
**Tarefa: estender o saves_continuo para saves de cartucho (bateria), reaproveitando tudo isso.**

Fatos medidos em 29/11 (confira, não confie cegamente):
- Deck (RetroArch flatpak): `savefile_directory = ~/Emulation/saves/retroarch/saves`, `sort_savefiles_enable = true`
  → `~/Emulation/saves/retroarch/saves/<núcleo>/<nome da ROM sem extensão>.srm`; pastas de núcleo vistas:
  `mGBA`, `Nestopia`, `Genesis Plus GX` (SNES: provavelmente `Snes9x`; GB/GBC: `Gambatte` ou `mGBA`).
  Núcleo usado por console: ver a configuração do EmuDeck/ES-DE ou `dc/` (grep "mgba_libretro", "snes9x").
- RG505 (SD `/storage/7629-D7E8`): save AO LADO da ROM, pastas `GBA/ GB/ GBC/ NES/ GENESIS/ MS/` (SNES está dentro
  de `NES/` — ver `jogos_de` no agente). Extensões vistas: `.srm` (RetroArch) e `.sav` (outro emulador, ex.:
  `GBA/PK Perfect FR DX v5.sav`). Para GBA/SNES/NES o conteúdo é o mesmo binário da bateria: muda só a extensão.
- Ligação jogo↔jogo: muitos jogos do Deck vieram do RG505 por `dc/trazer_rg505.py` (registro "ingested" no
  sync-state, com sha256 da ROM). Use isso primeiro; depois nome da ROM normalizado (sem extensão/"(Track N)").
  Jogo sem par claro: NÃO sincroniza (lista em "sem par" no texto do /saves).

Regras específicas:
1. Tamanho diferente entre os lados (núcleos que gravam blocos diferentes) → não copia, vira conflito com explicação.
2. Ao escrever no RG505, mantenha a extensão que já existe lá (se não existe, `.srm`); no Deck sempre `.srm` na pasta
   do núcleo certo.
3. Nunca apagar save; cópia de segurança antes (mesmo mecanismo de hoje); não escrever com o jogo aberto em nenhum
   dos dois (no RG505: o agente confere o app em primeiro plano antes de cumprir o pedido).
4. Primeira ativação em modo SIMULAÇÃO: `python3 -m dc.saves_continuo simular` mostra o que copiaria, sem escrever.
   Só depois de o dono ver o resultado é que liga de verdade (chave em config, padrão desligado para cartucho).
5. Testes: cada regra acima com teste (pastas falsas em tmp_path; sem aparelho). Bug achado = teste no mesmo commit.

Pronto quando: testes passando (`python -m pytest -q -p no:cacheprovider`), `ruff` limpo nos arquivos mexidos,
`/saves` no bot mostrando os jogos de cartucho pareados, simulação rodada no Deck com o resultado colado aqui embaixo,
commit + `python tools/implantar.py deck@<tailscale do Deck>` (o dono autorizou implantar ESTE item).
Pode ler o RG505 por `adb` (só leitura: `ls`, `find`, `stat`, `pull` para pasta temporária); escrever nele só pelo
agente do PC, nunca à mão.

## 🎯 OBJETIVO DO DIA 30/11 (pedido do dono, manhã) — substitui a ordem do N-C/N-D abaixo
"Comece pelos ports que a comunidade já fez: gere um port nativo, simule e compare com o da comunidade; com resultado
igual ou melhor, vamos para jogos que nunca tiveram port. Franquias de interesse: GOD OF WAR e DEVIL MAY CRY. Pense
também em tradução e em tudo do ecossistema (Commander Play, saves, Steam), não só desempenho. À noite: deixar pronto
para testar no Deck no mínimo UM jogo igual ao da comunidade e UM jogo novo."

1. **Piloto "igual ao da comunidade" = Ship of Harkinian (Zelda OoT)** — o port já está instalado no Deck pela versão
   oficial (`~/Applications/SoH/SoH-9.3.1.appimage`) com a ROM do dono `oot.z64` (sha1 41b3bdc4…, NTSC 1.2).
   - Build do código-fonte OFICIAL (github.com/HarbourMasters/Shipwright, tag da 9.3.1), no WSL, reproduzível
     (`-march=x86-64-v3`, dependências fixadas, hashes, manifesto). Licença: conferir na fonte e registrar.
   - Comparação build nosso × AppImage oficial: tamanho, bibliotecas, inicia/sai, geração do .otr a partir da ROM,
     e no Deck (à noite, com o dono): FPS/frametime com mangohud em cena fixa, controles, áudio, save.
   - Pacote pronto para instalar no Deck SEM substituir o oficial (`~/Applications/SoH-commander/`) + atalho Steam
     separado "Zelda OoT (port nativo — build Commander)" + rollback = apagar a pasta. NÃO instale sozinho; deixe o
     script `tools/native/instalar_soh.sh` e o passo-a-passo em `docs/native-engine/PILOTO_SOH.md`.
   - Tradução: verificar se existe PT-BR de fã para o SoH (mod/.otr) e registrar.
2. **Primeiro port novo: Devil May Cry (PS2) / God of War (PS2) via recompilação estática** — pesquisar com fonte:
   PS2Recomp (e similares) — licença, estado, o que já rodou de verdade. Experimento real com o ELF do disco do
   dono (DMC3 PS2 está na biblioteca do Deck: ler só, copiar o ELF para uma pasta de trabalho, NUNCA baixar jogo):
   rodar o recompilador, quantas funções traduz, o que compila, o que falta no runtime (GS/VU/IOP/SPU2).
   Resultado honesto em `docs/native-engine/DMC_GOW_PS2.md`: estado, bloqueios, próximos experimentos. Não
   prometa jogo rodando sem evidência. God of War: Ascension (PS3) continua na pesquisa N-D.

## 🧱 CODEX — ETAPA 3 EM DIANTE (30/11, para as 10 h até o dono chegar; faça em ordem, sem parar entre itens)
Regras de sempre: só na branch codex/native-engine-30-11 em C:\dev\dc-codex, sem push, sem Deck, sem rodar jogo,
testes + ruff a cada commit, diário em docs/native-engine/DIARIO_CODEX.md. Se o limite acabar, pare num commit limpo.
3. **Instalador de port pelo Commander** (`dc/native/instalar.py`): generaliza `tools/native/instalar_soh.sh` — instala
   um pacote com MANIFESTO (sha256) em `~/Applications/<port>-commander/` ao lado de qualquer versão oficial, cria o
   atalho Steam pelo `plugin_bridge` com artes (reusar `dc/artwork.py`), registra no dc/native, rollback =
   desinstalar (apaga só a pasta dele e o atalho). Nunca escreve sobre saves; saves do port ficam na pasta do port e
   entram na cópia de segurança existente (`dc/copia_saves.py`/Time Machine). Testes com HOME falso.
4. **Escalonador de recursos do laboratório** (`dc/native/recursos.py`): mede CPU, RAM, GPU/VRAM (nvidia-smi),
   temperatura quando houver, disco; decide quantos workers e se pode rodar; pausa quando o dono usa o PC/GPU
   (jogo, Sunshine/streaming — mesma ideia de `gpu_ocupada()` do agente do PC). Perfil opt-in, desligado por padrão.
   Testes com leituras falsas.
5. **Worker da fila** (`python -m dc.native worker`): pega tarefas da fila (lease/heartbeat), roda os passos
   determinísticos de build já documentados (`docs/native-engine/PILOTO_*.md`) como comandos registrados com
   evidência; NÃO roda jogos; respeita o escalonador. Testes com comandos falsos.
6. **Pesquisa Fase D — God of War: Ascension (PS3)** em `docs/native-engine/gow-ascension.md`: estado no RPCS3
   (página oficial de compatibilidade, data), projetos de recompilação/decompilação PS3 existentes (licença, commits,
   maturidade, evidência real), o que exigiria (PPU/SPU/RSX), gargalos conhecidos no Deck, plano de experimentos
   que dá para começar sem o jogo, e o que exige do dono. Mesmo formato para DMC4 (PS3) e God of War III (PS3).
7. **Pesquisa Fase E — candidato PS4** (`docs/native-engine/ps4-candidato.md`): shadPS4 e projetos de port;
   escolher 1 jogo por viabilidade e interesse do dono (God of War 2018 já existe no PC — anotar), com evidências.
8. **Tradução no port nativo** (`docs/native-engine/TRADUCAO.md` + código se couber): como o port preserva a
   dublagem/legenda do disco do dono (PS2 lê do ISO), como aplicar patch de tradução da comunidade
   (`dc/traducao/comunidade.py`) ANTES do build do port, e o que fazer quando o patch muda o executável.
9. Depois disso: revise o seu próprio código da etapa 1-8 procurando bugs, e siga a diretriz (Fases D→G).

## 📌 QUANDO O PRODUTO VOLTAR: busca de tradução SÓ SOB DEMANDA (dono, 04/12)
A tarefa agendada "procurar tradução da comunidade" (a cada 2 h) foi DESLIGADA: abria uma sessão do Claude 12×/dia
mesmo sem jogo novo. Refazer na lógica dos ports nativos: só roda quando um jogo é baixado/recebido. O `receber`
(dc/receber.py) já põe o jogo na fila `procurar` (dc/traducao/comunidade.py); falta o gatilho: ao entrar item novo
na fila, o agente do PC dispara UMA rodada de busca (e nada quando a fila está vazia).

## ⛔ FREIO DO DONO (30/11): leia docs/native-engine/PERFIS_DISPOSITIVOS.md — Remaster só cinemáticas até um port rodar e ser MEDIDO no Deck; toda melhoria tem variante por dispositivo.

## 🎨 RADAR: COMMANDER REMASTER (pedido do dono 30/11 — no radar, não agora)
Diretriz: `docs/native-engine/DIRETRIZ_REMASTER.md`; mapa de integração: `docs/native-engine/REMASTER.md`.
Durante as etapas 2-9 do Codex: só deixar os PONTOS DE INTEGRAÇÃO prontos (edição como dimensão do projeto no
dc/native: Original/Native/Enhanced/Remastered/Ultimate; tarefas de remaster na mesma fila e grafo; cache por
conteúdo+parâmetros). Implementação de texturas/áudio/vídeo depois que um port nativo rodar no Deck.

## 🚀 NATIVE ENGINE / PORT LAB (pedido do dono 29/11, 23h45 — o projeto GRANDE do Codex, logo depois dos saves)
Diretriz completa do dono: `docs/native-engine/DIRETRIZ_DO_DONO.md` (LEIA INTEIRA antes de começar; é a fonte de
verdade do escopo, critérios e proibições). Resumo do pedido: "sem mexer no que existe e funciona, gaste todos os
tokens estruturando e começando esse projeto; é um módulo dentro do Commander Play que vai revolucionar o projeto".

**Regra de ouro desta fase: NADA do que existe muda.** Tudo novo vive em `dc/native/` (pacote Python), `docs/native-engine/`,
`tests/native/` e, se precisar, `tools/native/`. A única ligação permitida com o resto é LER (biblioteca, ports_nativos,
gpu_ocupada do agente do PC). Integração ao Play/Telegram (Fase F) fica para depois, revisada pelo Claude.
A suíte inteira (`python -m pytest -q -p no:cacheprovider`) tem que continuar passando a cada commit.

Fatos já medidos (29/11): PC = Acer Nitro V15, RTX 3050 Laptop 6 GB (driver 621.01), 32 GB RAM, Windows 11 + WSL2
Ubuntu (parado), Ollama em `C:/Users/guilh/AppData/Local/Programs/Ollama` (modelos: `ollama list`). Deck = Steam Deck
(Zen 2 / RDNA 2), SteamOS. GPU do PC é usada pelo dono para jogos/streaming: o laboratório NUNCA roda pesado com o dono
usando o PC (use a mesma ideia de `gpu_ocupada()` de `tools/pc/rg505_agente.py`). Perfil de laboratório: opt-in,
DESLIGADO por padrão (o dono liga depois); sem mexer em plano de energia, sem overclock.

Ordem de trabalho (cada passo = commits pequenos com testes; registre tudo em `docs/native-engine/DIARIO.md`):
- **N-A — inventário FEITO pelo Claude (30/11): `docs/native-engine/INVENTARIO.md`; WSL já tem gcc/clang/cmake/ninja/SDL2 e 24 GB. Falta a ARQUITETURA e as licenças:**
  **N-A Inventário e arquitetura** (`docs/native-engine/ARQUITETURA.md`): inventário real do PC (CPU, GPU, VRAM, RAM,
  disco livre, WSL, toolchains: gcc/clang/cmake/ninja no WSL, Python, Ollama + modelos) e do Deck (só leitura por ssh);
  mapa do que o Deck Commander já tem e será REUSADO (ports_nativos, ports_radar, fila, paths, contracts, quality,
  backup/quarantine, isolamento de testes); módulos da diretriz §5 → onde cada um entra; riscos; licenças das
  ferramentas candidatas (N64Recomp, XenonRecomp, RPCS3, shadPS4, Ghidra, LLVM, SDL, Vulkan) com link e licença
  verificados na fonte (não de memória). Decisões em `docs/native-engine/DECISOES.md`, bloqueios em `BLOQUEIOS.md`.
- **N-B Esqueleto que funciona** (`dc/native/`): (1) estados da diretriz §9 como enum + transições válidas;
  (2) fila persistente de tarefas por jogo/edição/etapa: JSON atômico (reuse `dc/arquivo_json.py`), idempotente, lease +
  heartbeat, retry limitado, cancelar/pausar/retomar, detecção de "sem progresso"; (3) monitor de recursos (CPU, RAM,
  GPU/VRAM via nvidia-smi, temperatura quando houver, disco) que decide quantos workers e se pode rodar agora;
  (4) armazenamento de evidências por jogo (`<state>/native/<jogo>/evidencias/` com hash, comando, saída, data);
  (5) Quality Gate mínimo: CERTIFICADO só com todas as evidências exigidas presentes (teste mostra que sem evidência
  não certifica); (6) CLI `python -m dc.native status|pedir|tarefas|pausar|retomar|cancelar`. Testes de tudo.
- **N-C Piloto de ponta a ponta com jogo 100% aberto** (código E dados com licença livre que permite build e uso;
  registre licença e link): escolha um pequeno (critério: compila em Linux x86-64 com CMake/SDL, tem controle).
  Pipeline: baixar SÓ o código/dados livres do repositório oficial → build reproduzível no WSL (dependências fixadas,
  hashes, SBOM simples) → artefato + manifesto → validação automática que dá para fazer sem tela (inicia, sai, roda
  modo demo/benchmark se o jogo tiver) → evidências. NÃO instale no Deck: deixe o artefato e o passo-a-passo de
  instalação/rollback prontos; o Claude revisa e instala.
- **N-D God of War: Ascension — pesquisa** (`docs/native-engine/gow-ascension.md`): estado atual no RPCS3 (página de
  compatibilidade, data), projetos de recompilação PS3 existentes (nome, licença, últimos commits, maturidade,
  evidências reais), o que seria preciso (PPU/SPU/RSX), gargalos conhecidos no Deck, plano de experimentos e o que
  exige do dono (o disco/arquivos dele — NUNCA baixe o jogo). Mesmo formato para escolher 1 candidato PS4 (shadPS4).
- Depois disso, siga a diretriz (Fases D→G) enquanto houver tokens, sempre com o ciclo da §15.

Proibições extras: nunca baixar jogo/ISO/ROM/firmware/chaves; nunca rodar binário baixado fora de ambiente isolado
(WSL/container); nunca código vazado ou contorno de DRM; nada de "60 FPS" sem medição real no Deck; nenhuma
porcentagem inventada de progresso.

## DEPOIS: PORT COM UM CLIQUE (pedido do dono 29/11)
Hoje a aba Ports (`dc/ports_nativos.py`, catálogo `config/ports-nativos.json`) só ACOMPANHA. O dono quer: na página
do port, um botão "Instalar" que (1) confere se o jogo base está na biblioteca e com a versão que o port aceita
(ex.: Ship of Harkinian = OoT NTSC 1.0/1.1/1.2 ou PAL GC, por sha1 — lista no README do port); (2) se não tiver,
TUDO AUTOMÁTICO (pedido do dono 29/11: "dá pra deixar automático?"): o mesmo clique procura o jogo base nas fontes do
dono (`painel.buscar` + `painel.buscar_baixar`, o mesmo caminho do "Onde baixar"), escolhe o resultado da versão que o
port aceita (região/revisão no nome, como `comunidade.combina_versao`), pede o download e deixa um "port esperando
jogo" em data/; quando o download termina (`receber`), confere o sha1 e segue sozinho para o passo 3. Nenhum
resultado com a versão certa → avisa no Telegram e na página ("nenhuma fonte tem a versão X") em vez de baixar outra;
(3) com o jogo certo na biblioteca, baixa SÓ o port do
release oficial do GitHub (AppImage Linux), coloca em `~/Applications/<port>/`, copia a ROM para onde o port pede e
cria o atalho na Steam com as artes. Modelo do que já foi feito à mão: `~/Applications/SoH/` (wrapper `SoH.appimage`).
Nunca baixar o jogo/ROM; só o port.

## ONDE PARAMOS (29/11/2026, 22h) — retomar daqui
- Celular: FEITO e testado — "Jogar" do app abre direto o emulador (Anguna rodando no RetroArch). Usar o RetroArch do
  SITE OFICIAL (pacote com.retroarch.aarch64, permissão READ/WRITE_EXTERNAL_STORAGE via `pm grant`), não o da loja
  (com.retroarch só lê as pastas dele → tela preta). Núcleos: .so do buildbot oficial em RetroArch/downloads e
  "Instalar ou restaurar núcleo" (o toque não funciona no RetroArch oficial; navegar com teclas: Enter=66,
  Backspace=67 volta, setas 19/20, Home=122, End=123). tools/pc/adb_tocar.py toca em botões pelo texto.
- Bug do app: depois do download a tela fica em "Baixando…" até reabrir a página.
- POCO: tempo de tela mudado para 30 min no teste; Wi-Fi de casa agora é outro (Lacerda_Wifi) — conferir se é medido
  (`cmd netpolicy list wifi-networks`) e marcar não medido se o download "só Wi-Fi" travar.
- RG505: conversão do GameCube .7z → .iso RODANDO pelo cabo (log D:\DeckCommander
g505-cube.log). Depois: conferir no
  Daijishō se a plataforma GameCube lista os 12 jogos. Em seguida: saves de cartucho (item 6 abaixo).
- Meta do dono: "fechar a versão inicial para teste" — revisar PENDENCIAS_DO_DONO.md e testar com ele.

### 0. AUDITORIA GERAL — FEITO 30/11/2026 (Codex; pendências externas registradas em `AUDITORIA_CODEX.md`)
Objetivo: achar o que está quebrado, inconsistente ou arriscado ANTES da versão inicial de teste. Resultado em
`docs/execution/AUDITORIA_CODEX.md` (achado, arquivo:linha, gravidade alta/média/baixa, como reproduzir, correção sugerida).
1. Testes: `python -m pytest -q -p no:cacheprovider` no PC; listar testes que dependem da máquina (rede, disco, hora).
2. Código: `python -m ruff check dc tools tests`; exceções engolidas que escondem erro real; caminhos fixos; segredo ou
   IP real no repositório (`git grep -nE "100\.[0-9]+\.[0-9]+\.[0-9]+|192\.168\."` fora de docs).
3. Segurança da API (dc/api.py): rotas sem token, X-DC-Local, /play/ e /v1/play/imagem (caminhos), limites de corpo.
4. Coerência dos documentos: PENDENCIAS_DO_DONO.md, COMMANDER_PLAY.md (matriz), MASTER_REQUIREMENTS.md vs. o código.
5. App Android (mobile/): `./gradlew assembleDebug lint`; permissões e <queries>; o que acontece sem Tailscale.
6. Frontend do Play (dc/play/): `node --check`; navegação por controle; textos em português; acessibilidade básica.
REGRAS: só ler e testar. Corrigir apenas achado ALTO, com teste de regressão no mesmo commit; o resto vai para o
relatório. Não implantar no Deck sem avisar o dono. Não mexer nos aparelhos (Deck/RG505/POCO) durante a auditoria.

## Fila (na ordem)

### 1. Zelda OoT (Switch 2): FEITO 29/11 23h — convertido (base/exefs/main), atalho switch2-the-legend-of-zelda-ocarina-of-time
  na Steam; .nup do Deck na quarentena (24 GB, pode apagar depois do teste); cópia original no PC em D:. Falta só o
  dono jogar. Causa da implantação travada: testes dividiam a quarentena no Deck (corrigido em tests/conftest.py).
### (histórico do item 1)
- A cópia PC→Deck roda escondida (processo powershell; registro em `D:\DeckCommander\transferencia-zelda.log`).
  Pronto quando o registro mostrar a conferência sha256 e "instalado". NÃO rode outra cópia ao mesmo tempo.
- Depois: `python tools/implantar.py deck@<tailscale-do-aparelho>`. Se parar no teste
  `test_remove_plan_then_apply_moves_to_quarantine`: ele falha no Deck junto com `test_catalogo_downloads.py`
  (também com o código antigo), começou com a cópia em andamento. Repita depois que a cópia terminar. Se continuar
  falhando, investigue a ORDEM: `~/.local/share/deck-commander/venv/bin/python -m pytest -q tests/test_catalogo_downloads.py
  tests/test_dedup_remove_quality.py` dentro de `/tmp/dc-new` no Deck; ache o estado que vaza (2 entradas na quarentena).
- Com a implantação feita, o bot converte sozinho em até 10 min (`dc/converter.py`: .nup → pasta com base/exefs/main,
  original vai para a quarentena). Para forçar: no Deck `cd ~/deck-commander && python3 -m dc.converter`.
- Pronto quando: `~/Emulation/roms/switch2/The Legend of Zelda Ocarina of Time/base/exefs/main` existe e o jogo aparece
  na biblioteca da Steam (launch-map tem console switch2).

### 2. Celular (POCO): emuladores
- 29/11 (Claude): instalados pela Play Store RetroArch, PPSSPP, Dolphin, DuckStation, melonDS. ARMSX2 2.9.7 (PS2,
  apk a15) e Azahar 2127.1 (3DS) baixados do GitHub oficial com sha256 conferido em
  scratchpad/apks; o HyperOS pede confirmação NA TELA a cada `adb install` (sem confirmação = USER_RESTRICTED).
  ATUALIZAÇÃO: ARMSX2, Azahar e Eden v0.2.1 'standard' (site oficial eden-emu.dev, sem hash publicado; sha256 local
  befbf70b1a05715811fe092ef9cf71e6f1c1672008a6c5caa31d633e99615668) INSTALADOS. Para instalar por adb no HyperOS use
  tools/pc/adb_instalar_hyperos.py (instala e toca no aviso "Instalar"). PS3 não instalado (MediaTek/Mali).
  Eden: instalar prod.keys e firmware pelo menu do Eden a partir de /sdcard/DeckCommander/Switch.
  FALTA: em cada emulador apontar a BIOS para /sdcard/DeckCommander/BIOS e a pasta de jogos do app Commander
  (/sdcard/Android/data/br.deckcommander.mobile/files/jogos); testar 1 jogo.
- O dono instala pela loja (você só abre a página): `adb shell am start -a android.intent.action.VIEW -d "market://details?id=<id>"`.
  Confirme o nome do app na tela antes de pedir para instalar. Candidatos (confira o id na loja):
  RetroArch `com.retroarch` · PPSSPP `org.ppsspp.ppsspp` · DuckStation `com.github.stenzek.duckstation` ·
  Dolphin `org.dolphinemu.dolphinemu` · melonDS `me.magnum.melonds` · Azahar (3DS, página oficial no GitHub).
  PS2 e Switch no Android: só com a fonte que o DONO indicar.
- BIOS/chaves já estão no POCO: `/sdcard/DeckCommander/BIOS` e `/sdcard/DeckCommander/Switch` (apontar em cada emulador).
- Pronto quando: um jogo baixado pelo app do Commander abre no emulador do celular.

### 3. Commander Play — leva 4 (seções §18, §21, §22, §19 da matriz)
- FEITO 29/11 (Claude): botão "Maratona" na fileira da franquia (play.maratona) e "Sem spoilers" no Perfil (sinopse
  curta com "mostrar tudo"). Commit no GitHub; entra no Deck na próxima implantação (item 1). FALTA: página própria da
  franquia (opcional). §21 trailers: FEITO 29/11 (play.trailer, loja da Steam). §19 versões por plataforma: FEITO 29/11 (relacionados tipo versoes).
- §18 Franquia: página própria (nova aba ou tela) com `descobrir.franquia()` (ordem de lançamento, Wikidata), marcando
  o que o dono tem/zerou, e botão "Maratona" que põe todos em "Minha lista" com estado `quero` (SEM baixar nada).
  Backend em `dc/play.py`, rota em `dc/api.py` (`_play`), tela em `dc/play/play.js`. Teste em `tests/test_play.py`.
- §22 Sem spoilers: opção no Perfil (`perfil-gamer.json`, campo `sem_spoilers`); quando ligada, a sinopse mostra só
  a 1ª frase com botão "mostrar tudo". Teste.
- §21 Trailers: só fonte oficial. Para jogos de PC/Steam, a API pública de vídeos da loja Steam. Botão "ver trailer",
  nunca automático, nunca com jogo aberto. Se não houver fonte oficial, não mostre nada.
- Depois de cada parte: `node --check dc/play/play.js`, testes, commit, implantar, e conferir a tela pelo túnel
  (`ssh -L 18766:127.0.0.1:8766 deck@<tailscale-do-aparelho>` e abrir `http://localhost:18766/play/`).

### 4. Automatizar chaves/BIOS para aparelho novo
- 29/11 (Claude): POCO já recebeu nas pastas padrão de cada emulador (Android/data/<pacote>/files):
  DuckStation e ARMSX2 → bios/ (15 arquivos); Eden → keys/ (prod.keys, title.keys) e nand/system/Contents/registered
  (238). PC: Ryujinx portable e PCSX2 bios. Se um emulador pedir a pasta na 1ª abertura, apontar para essas.
- Hoje foi manual (ver PENDENCIAS). Criar uma rotina que, quando um aparelho novo aparece (batimento), lista o que
  falta (prod.keys, firmware, BIOS PS1/PS2) e copia dos arquivos DO DONO que já estão no Deck. Nunca baixar.

### 5. Pequenos
- Controle 3DS: FEITO 29/11 (tools/deck/controle_azahar.py, Steam Virtual Gamepad 28de:11ff, guid
  03000000de280000ff11000001000000, backup qt-config.ini.antes-controle-*). Wii U (Cemu) e PS3 (RPCS3) nunca foram
  abertos (sem arquivo de config): o dono abre cada um 1 vez; depois dá para aplicar o mesmo guid. Ideal: levar isso
  para dc/controls.py com teste.
- Ship of Harkinian (Zelda OoT nativo) instalado em `~/Applications/SoH` com a ROM do dono; o 1º uso monta os arquivos
  (teste do dono). Majora's Mask: mesmo grupo (2 Ship 2 Harkinian), ROM no RG505 — só se o dono pedir.
- Tradução: 3 jogos na fila (KH FM, KH2 FM, Sonic); `/traduzir status` no bot mostra o andamento. IA local do PC
  (Ollama) faz o trabalho. 24 jogos sem tradutor automático: só com patch da comunidade (radar já roda).
