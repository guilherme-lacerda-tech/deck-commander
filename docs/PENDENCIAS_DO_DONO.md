# O que falta e depende de você — Deck Commander 2.0 (29/11/2026)

Tudo o que dava para fazer sem você está feito, instalado no Deck (1297 testes no próprio Deck, revisão 16/16) e no
GitHub. A lista abaixo é só o que precisa da sua mão, do seu teste ou de um aparelho que eu não alcanço.
Estado de cada requisito: `docs/execution/MASTER_REQUIREMENTS.md` e `docs/execution/RECONCILIACAO_2.0.md`.

## 1. Fazer uma vez (5 minutos)

1. **Agente do RG505 e do PC a cada 10 min.** O Windows não me deixa criar tarefa agendada. No PowerShell:
   ```
   Register-ScheduledTask -TaskName "DeckCommander RG505 agente" -Action (New-ScheduledTaskAction -Execute "C:\Users\guilh\AppData\Local\Programs\Python\Python312\pythonw.exe" -Argument '"C:\dev\dc-consolida\tools\pc\rg505_agente.py"') -Trigger (New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 10)) -Settings (New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -Hidden -MultipleInstances IgnoreNew)
   ```
   Sem isso, RG505 e PC só aparecem no `/dispositivos` quando eu rodo o agente.
2. **Desbloquear o RG505 e me avisar** (ele tem senha na tela, e eu não digito senha sua). Os jogos já estão
   organizados no cartão, um console por pasta: 3DS, CUBE, MS, GB, GBC, GENESIS. Com ele desbloqueado eu ligo cada
   plataforma do Daijishō à sua pasta.
3. Listas de conferência: PS2 já baixada (14.959 discos). Se quiser as outras: `/dats baixar psx`, `/dats baixar psp`.

## 2. Testar jogando (o que só dá para provar com você no controle)

| O quê | Como | O que me dizer |
|---|---|---|
| DMC3 na luta com o Vergil | jogue a luta normalmente; o desempenho é medido sozinho | se engasgou e em que momento; eu leio `/desempenho` |
| Save states | num jogo de PS2: L4 salva, R4 carrega, L5 abre o histórico, direcional + A escolhe | se o histórico ficou em ordem e se travou ao salvar |
| Cheats | `/cheats <jogo retrô comercial>` (ex.: um de SNES ou GBA), ligar 1, abrir o jogo | se o cheat funcionou |
| Tradução dentro do jogo | abra um jogo traduzido pela IA e veja menus e acentos | frase estranha: foto com `/corrigir <jogo>` |
| Buscar/baixar pelo painel | Decky → Deck Commander → Buscar jogos → um jogo grátis | se o download começou e chegou à biblioteca |
| Coleções no Steam | `/marcar <jogo> = zerado` e `/marcar <outro> = favorito` | se as coleções "Zerados" e "Favoritos" apareceram |
| Modo viagem | `/viagem 2` antes de sair de casa | se a lista bate com a realidade |
| Voltar atualização | só se algo quebrar depois de uma atualização: `/voltar` | se voltou ao normal |

## 3. Aparelhos que eu não alcanço

| Aparelho | O que fazer | Depois disso eu faço |
|---|---|---|
| **Deck do seu irmão** | mandar o `Instalar-Deck-Commander-1.0.sh` + `COMO-INSTALAR-Deck-Commander-1.0.txt` (pasta Downloads) e a chave do Tailscale | termino a instalação pelo acesso remoto, ligo família/multiplayer e testo o netplay |
| **POCO X7 Pro** | Tailscale no celular + depuração USB + cabo no PC uma vez (`mobile/README.md`) | instalo o app, pareio e sigo com instalação sob demanda e streaming no celular |
| **Servidor Debian** | não existe na sua rede hoje; só se você quiser montar um | migro catálogo/bot para ele, com o Deck continuando independente |
| **RetroAchievements** | `/conquistas configurar <usuário> <chave>` | conquistas no resumo e no passaporte do jogo |

## 4. Decisões suas (não mudo sem você)

- PCSX2: atualização autorizada por você; roda sozinha quando o jogo fechar, com cópia e conferência de cada save
  (`/tmp/pcsx2-atualizar.log` no Deck). É a mesma versão 2.6.3 recompilada (bibliotecas de sistema mais novas).

- **Encoder do Sunshine:** está em QuickSync (Intel). O NVENC da RTX 3050 costuma dar imagem melhor no streaming;
  pode ter sido escolhido assim por causa da tela virtual. Se quiser testar: interface do Sunshine → Audio/Video →
  Encoder → NVENC, e jogar um pouco pelo Moonlight.
- **PCSX2 tem atualização esperando** (`/emuladores`). O guardião testa e volta sozinho se quebrar; se preferir
  segurar até terminar o DMC3: no Konsole, `sudo flatpak mask net.pcsx2.PCSX2` (ele é instalado para o sistema, então
  precisa da sua senha).
- **Pokémon e jogos grátis de teste** aparecem em "o que jogar"/resumo porque eu os abri nos testes:
  `/marcar ascii war = arquivado` (e Super Tilt Bro, Anguna) tira da frente.

## 5. Novidades sem teste em aparelho (feitas em 29/11, madrugada)

- App do celular 0.2.0: "Baixar neste celular" (só Wi-Fi, reserva de 15 GB livres), "Jogar" (abre no emulador),
  "Liberar espaço" (save fica), "Jogar por streaming" (acorda o PC e abre o Moonlight). Testar quando o POCO for ligado.
- Saves do RG505 copiados com histórico para o Deck e para a nuvem quando mudam (`/saves rg505`).
- Convidado com lista própria de jogos e `/pedir <jogo>` (o pedido chega para você com botão).

## 6. O que ainda não existe (trabalho futuro, não precisa de você agora)

Do pedido Mobile: instalar/jogar NO celular, streaming iniciado pelo app, continuidade de saves entre aparelhos.
Do pedido 2.0: bibliotecas e saves separados por usuário e filtro infantil (§33 — hoje há só dono/convidado),
HomeLab real (sem servidor), monitoramento/backup do HomeLab. Lista completa em `RECONCILIACAO_2.0.md`.
