# O que falta e depende de você — Deck Commander 2.0 (29/11/2026)

Tudo o que dava para fazer sem você está feito, instalado no Deck (1297 testes no próprio Deck, revisão 16/16) e no
GitHub. A lista abaixo é só o que precisa da sua mão, do seu teste ou de um aparelho que eu não alcanço.
Estado de cada requisito: `docs/execution/MASTER_REQUIREMENTS.md` e `docs/execution/RECONCILIACAO_2.0.md`.

## Feito em 29/11 (madrugada, 2ª parte)

- RG505: cada console ligado à sua pasta no Daijishō (GB 3, GBC 3, Genesis 3, Master System 21, 3DS 1, PSP 35).
- PCSX2 atualizado (mesma versão 2.6.3 recompilada); 28 arquivos de save/config conferidos, todos iguais.
- Continuar o jogo em outro aparelho: saves de PSP, PS1 e PS2 iguais entre Deck e RG505 (rodou de verdade: 9 saves
  vieram do RG505 para o Deck, o MGS foi do Deck para o RG505). `/saves continuo`.
- Painel novo do Decky conferido no aparelho.
- Vitrine "Explorar jogos" (painel → Biblioteca → Explorar): prateleiras Nos seus aparelhos, Mais bem avaliados
  (console + gênero) e Lista de desejos; ficha com capa, resumo da Wikipédia e Baixar (RG505/PC por cópia, o resto
  pelas fontes do bot). Nada entra na biblioteca até baixar. Conferido no Deck. API pronta para o celular
  (/v1/vitrine); a tela no app do celular vem quando o POCO estiver conectado.

## 1. Só você pode fazer

1. **Cartão de PS2 em conflito** (`Mcd001.ps2`): o do Deck tem o seu DMC3; o do RG505 tem outros jogos. O cartão é
   um arquivo só com vários jogos dentro, então um lado tem de valer. No bot: `/saves usar ps2/Mcd001.ps2 deck` (ou
   `rg505`). O outro fica guardado na cópia de segurança.
2. **Sunshine em NVENC:** dois cliques em "Sunshine - testar NVENC" na área de trabalho e aceitar o aviso do Windows.
   Se o NVENC não funcionar, ele volta sozinho para QuickSync. Para voltar quando quiser: "Sunshine - voltar para
   QuickSync". (Em 23/10 a automação já tinha anotado que a NVIDIA não conseguiu codificar a tela virtual.)
3. Testar jogando: DMC3 (Vergil), save states L4/R4/L5, um cheat retrô, uma tradução, baixar pelo painel, as coleções.
4. Deck do irmão (instalador e guia na pasta Downloads).
6. **POCO X7:** instalar o Tailscale na mesma conta (o app do celular só fala com o Deck pelo Tailscale). Depois,
   depuração por Wi-Fi → "Parear com código" e me passar o IP do Tailscale do POCO + porta + código; ou um cabo USB
   uma vez (`mobile/README.md`).
7. Testar jogos que vieram do RG505: Sonic (Master System) e Castlevania SOTN (PS1) já estão na biblioteca.
5. RetroAchievements: `/conquistas configurar <usuário> <chave>`.

## 2. Ainda falta do projeto (trabalho meu, não depende de você)

- GameCube no RG505: os 12 jogos estão em .7z (5,9 GB) e o Dolphin não abre .7z; precisa converter para .rvz
  (formato comprimido do Dolphin) — transferência longa pelo Wi-Fi.
- Saves de cartucho (GBA/SNES/NES) entre Deck e RG505: nomes de arquivo diferentes em cada emulador (.sav x .srm).
- Telas internas do painel ainda no estilo antigo (a tela inicial já é a nova); revisão final de design.
- RetroArch no RG505 e atualização dos emuladores do RG505 com cópia.
- App do celular sem teste no POCO; HomeLab (não há servidor).
- Zelda Ocarina of Time (Switch 2, dump do dono, 25,6 GB): movido para `D:\DeckCommander\Jogos\switch2\The Legend of
  Zelda Ocarina of Time\` (mesma organização do Bananza) e enviado ao Deck. PARA O TESTE: o Lichii (Switch 2) do Deck
  abre o jogo extraído (base/exefs/main); a ferramenta de conversão `nxconvert` vem dentro do Lichii, mas não responde
  pela linha de comando — usar pelo menu do Lichii (abrir o .nup / converter) e depois eu crio o atalho. Os
  "Eden NX2.zip" e "Eglantine V 0.5.1.rar" da pasta original vieram da internet sem origem conferida: não executei.
- Conversão automática (dc/converter.py, commit no GitHub): Switch 2 .nup -> dump do Lichii pelo próprio Lichii
  (`eden-cli --unpack-nup`). AINDA NÃO IMPLANTADA no Deck: a implantação para num teste
  (test_remove_plan_then_apply_moves_to_quarantine) que falha junto com test_catalogo_downloads só no Deck, também com
  o código antigo, desde que a cópia do Zelda começou. Repetir `python tools/implantar.py` quando a cópia terminar
  (D:\DeckCommander	ransferencia-zelda.log); o bot converte o Zelda em até 10 min depois.
- Chaves/firmware/BIOS do dono espalhados em 29/11 (copiados do Deck, conferidos por hash): PC → Ryujinx
  `D:\Emuladores\Ryujinx\publish\portable` (prod.keys, title.keys, firmware) e PCSX2 `D:\Emuladores\PCSX2\bios`;
  POCO → `/sdcard/DeckCommander/BIOS` e `/sdcard/DeckCommander/Switch` (para apontar quando os emuladores forem
  instalados). Deck e Lichii do PC já tinham; RG505 já roda o que usa. Falta automatizar para aparelhos novos.
- Controles no padrão do Deck (A do Deck = A do jogo): Switch, Switch 2, RetroArch Nintendo (NES/SNES/GB/GBA, trocado
  em 29/11), DS, PS1, PS2, GameCube e Wii conferidos. Falta UMA vez, no modo desktop: 3DS (Azahar), Wii U (Cemu) e PS3
  (RPCS3) — abrir o emulador → Controles → escolher o controle.
