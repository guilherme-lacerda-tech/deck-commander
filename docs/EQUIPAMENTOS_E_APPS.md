# Equipamentos, app Android e Commander no Gaming Mode (12/12/2026)

Uma fonte só para tudo: a Commander API do Deck (`dc/api.py`). Web, app Android e Deck mostram as **mesmas telas**
(`dc/web/`), então uma transferência iniciada no celular aparece no Deck e no PC, um item do Vault cadastrado no PC
aparece no celular, e os avisos (port pronto, build entregue, transferência, falha) vêm do **mesmo histórico**
(`<state>/avisos_historico.jsonl`) que o bot manda ao Telegram. Nenhum banco, importador ou fila novo.

## App Android (Commander Mobile 0.5.0, versionCode 8)

- Abas: **Play** (igual ao Deck), **Commander** (Vault, arquivos com seleção múltipla, transferências, transferir e
  importar, Port, Remaster, IAs, administração dos workers, dispositivos, downloads, backup, avisos), **Aparelhos**.
- Assinado com a mesma chave das versões anteriores (`~/.android/debug.keystore` do PC; SHA-256 do certificado
  `213afd15…0c0a`): instala **por cima**, sem desinstalar, mantendo pareamento e configurações.
  **Essa chave é a única cópia: faça backup dela** (sem ela o próximo APK não instala por cima).
- Atualização pelo próprio app: Aparelhos → **Atualizar app** (ou Commander → Configurações). O app lê
  `/app/android.json`, baixa `/app/commander.apk`, confere o SHA-256 e abre o instalador do Android (você confirma).
  Na primeira vez o Android pede "instalar apps desconhecidos" para o Deck Commander.
- Notificações: a cada 15 min (WorkManager) o app lê `/v1/web/avisos`; avisa também quando há versão nova.
- Arquivos do celular: **Enviar arquivos deste celular → DESTINO** abre o seletor do Android (só os arquivos que você
  escolher; nenhuma permissão de "todos os arquivos"); envio em blocos de 8 MiB, retoma do ponto, SHA-256 no fim.
  **Baixar seleção neste celular** usa o gerenciador de downloads do Android (pasta Download/DeckCommander).
- Publicar uma versão nova (PC): `cd mobile && gradlew.bat assembleRelease`, depois
  `python3 -m dc.app_android <apk> --code N --name X.Y.Z` no Deck. O bot envia o APK ao Telegram uma vez por versão.

## Steam Deck (Gaming Mode First)

Commander Play ganhou o botão **Commander** (ou RB depois de Perfil). Ele abre as mesmas telas em modo controle:
direcional/analógico movem o foco, **A** ativa, **B** volta (no Início volta ao Play), **LB/RB** trocam de seção,
**Y** transfere a seleção. Alvos maiores para toque. Não precisa de modo desktop nem de navegador separado.

## Gerenciador de arquivos: equipamentos

O agente do PC (`tools/pc/agente_arquivos.py`, tarefa "DeckCommander Agente Arquivos") faz qualquer origem →
qualquer destino, com retomada e SHA-256, sem instalar nada nos outros aparelhos:

| Equipamento | Como | Situação em 12/12 | Para ficar pronto |
|---|---|---|---|
| PC (notebook, D:) | local | pronto | — |
| Steam Deck | SSH (chave do Commander) | pronto | — |
| PC auxiliar | SSH `worker-aux` (cabo) | offline | ligar o cabo/PC; nada a instalar |
| Servidor Debian | SSH | sem endereço | pôr `"alvo": "usuario@ip"` em `~/.deck-commander/agente_arquivos.json` → `dispositivos.debian` e autorizar a chave `deck_commander_ed25519.pub` |
| RG505 | ADB sem fio (IP do Tailscale, porta 5555) | offline | ligar no USB do PC uma vez com depuração USB: o agente liga o ADB sem fio sozinho |
| Smartphone | app (seletor do Android) e ADB sem fio (IP do Tailscale, porta 5555) | app pronto; ADB desligado | igual ao RG505 (o ADB sem fio some quando o celular reinicia) |

Equipamento desligado não trava nada: a transferência fica **aguardando equipamento** (sem gastar tentativas) e
começa sozinha quando ele volta. No Android só o armazenamento compartilhado (`/sdcard`) é acessível, como manda o
sistema.

## Commander Remaster (pronto para os builds do Codex)

Handoff do Codex (`coordenacao/handoff/entrada`) → atalho **original** na coleção "COMMANDER — TESTES
EXPERIMENTAIS" (`dc.experimental`, lançador próprio, build intocado) → benchmark (MangoHud + sensores) →
diagnóstico → variantes reversíveis → comparação nas mesmas condições → **validação de imagem** (captura do
gamescope; tela preta reprova), **áudio** (stream no PipeWire), **controles** (o jogo abriu /dev/input ou hidraw) →
aprovação só com ganho medido e sem regressão → perfil + atalho da variante → **rollback** pela web
(Remaster → Rollback) ou `python3 -m dc.experimental remover <id>`.
