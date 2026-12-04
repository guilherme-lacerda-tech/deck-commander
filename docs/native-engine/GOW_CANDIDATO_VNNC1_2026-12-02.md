# God of War 1 — candidato `gow-native-pc` v0.6.1

**Classificação:** baseline nativa candidata; não é Enhanced, Remastered ou
certificada para Steam Deck.

## Evidência executada

- Checkout isolado: `/home/guilh/native/gow-native-pc`, tag `v0.6.1`, commit
  `3ee49ad`. Nenhum runtime anterior, ISO, save ou instalação do Deck foi
  sobrescrito.
- O gate `python -m dc.native compatibilidade-elf` mediu o ELF dublado
  `SCUS_973.99`: SHA-1 integral `6ab75f15…`, SHA-256 integral `902c543e…` e
  SHA-1 de `.text` `8c6e61a95e84e88b01a0cea25b3824cf6b2cbe00`.
- O último valor coincide com o perfil público `games/gow1/game.toml` do
  candidato. A edição dublada altera dados, não o código recompilado; áudio,
  filmes e campanha ainda precisam de validação real.
- `bash build.sh --stages tools` passou no WSL. Compilar só o launcher, sem
  ISO, parou corretamente porque Qt 6.5+ não está instalado. Não houve
  instalação de pacotes, geração de jogo ou alteração no Deck.

## Próximas validações

1. Preparar ambiente de desenvolvimento separado compatível com SteamOS, sem
   tornar a partição do Deck gravável.
2. Compilar launcher/runtime e só então importar a ISO após conferir espaço,
   paths e backups; testar Desktop e Gaming Mode.
3. Medir a mesma cena com `GOW_PERF_DIAG=frames`: frame pacing, controles,
   áudio, filmes, save/restore, suspensão e retomada.
4. Só após baseline nativa estável integrar uma POC de cena real do Commander
   Remaster. Vídeo externo, texturas isoladas ou resolução não são prova.

## Fontes primárias

- https://github.com/Vnnc1/gow-native-pc/tree/v0.6.1
- https://github.com/Vnnc1/gow-native-pc/blob/v0.6.1/docs/linux.md

O upstream declara Linux/Steam Deck experimental e sem validação de hardware ou
desempenho; o Commander mantém essa limitação.

## Bloqueio físico desta rodada

O preflight SSH de leitura ao hostname do Deck foi recusado pela verificação de
chave do host. O Commander não aceitou chave nova nem desativou a validação;
nenhum arquivo do Deck foi lido ou escrito. A confirmação da identidade do host
é pré-requisito para as etapas físicas acima.
