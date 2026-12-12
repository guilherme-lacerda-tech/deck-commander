# Resultado Codex — 13/12/2026

## Execução física verificada — 12/12

- Artefato: `ps34_scene_stage`, cena técnica própria PS3/PS4, SHA-256
  `de38b2a165584522adb89b7329cced3e9ea89b70bb1f2f5bba852cbe842d9deb`.
- Build Linux x86-64 executado no WSL e transferido temporariamente ao Steam
  Deck por SSH com identidade estrita; hash remoto conferido antes da execução.
- O Steam Deck executou os modos `ps3` e `ps4`, gerando e conferindo
  `frame.ppm`, `audio.wav` e o relatório JSON em ambos os casos.
- Limite: o próprio relatório registra `gameplay_executed: false`. Não houve
  jogo comercial, dump, DRM, FPS, controle físico, Vulkan ou áudio físico
  validados. Este resultado não é um port jogável nem um handoff ao Remaster.

## Próxima frente executável

1. Usar o runtime/runner com entrada própria ou dump já autorizado pelo Vault;
   executar preflight isolado, compilação e teste físico sem alterar saves ou
   instalações oficiais.
2. Só emitir `coordenacao/handoff/entrada` quando houver executável
   reproduzível e identificado, com modalidade de execução e limites reais.

## Testes isolados PS2 no Deck — 12/12

- Teste físico no Steam Deck com `dcbuild`, vídeo e áudio SDL dummy,
  `--frames 90 --no-record` e cartão novo em diretórios temporários separados.
  O runtime de God of War I, God of War II e Shadow of the Colossus chegou
  ao limite de 90 quadros (retorno 0); não se comprovou menu ou gameplay.
- DMC3 parou após dois quadros: `missing code at 0x00602D70 (ra 0x00100C7C)`;
  retorno 0 do processo não representa sucesso de gameplay. Log:
  `/tmp/dc-ps2-smoke-nmukCzTZ/run.log` no Deck.
- Logs dos outros ensaios: `/tmp/dc-gow-smoke-tsUesqBP/run.log`,
  `/tmp/dc-ps2-smoke-9aGZOnxY/run.log` e `/tmp/dc-ps2-smoke-jUOPTpzj/run.log`.
  Não foram medidos controle, áudio físico, FPS ou estabilidade de jogo.

## PS3 e PS4 — engenharia

- ps3recomp compilou no WSL e passou prova com ELF sintético: loader PPU,
  HLE, thread e três quadros em backend de software. Não é gameplay.
- Bloodborne 1.00: análise identificou duas sequências candidatas a partir de
  assinaturas 1.09; correspondência de bytes não prova equivalência funcional.
  A ferramenta `dc.ps4.bbport_assinaturas` não modifica o jogo nem o runtime.
- PS4 é a prioridade. A integração Vault/Port foi testada localmente; ainda
  requer implantação e verificação da persistência no backend do Deck.

### Bloodborne 1.00 — análise estática de compatibilidade

- `bbport_assinaturas` identificou correspondências únicas para EVENT
  `0x1eb4068` e LOD `0x22462f4`. `bbport_fluxo` verificou destinos em
  segmentos executáveis; são candidatos, não provas de equivalência ou patches.
- A canonicalização das 686 importações da cópia 1.00 não alterou símbolos;
  não foi comprovada cobertura das bibliotecas nem execução. O verificador
  upstream aceitou os oito arquivos de shader examinados, sem validar todo o jogo.
- O offset de falha 1.00 citado pelo upstream está no segundo byte de uma
  instrução nesta cópia. É necessário log real para atribuir a falha a ela.
- O backend do Deck já contém as correções de identidade do Vault e de
  separação do estado de engenharia; o Vault permanece vazio até conclusão
  de uma transferência e confirmação individual persistida.

### Execução PS4 isolada no notebook

- shadPS4 0.21.0 Windows oficial, em diretório isolado, executou o código
  do homebrew próprio PS4AMPLIADOR e acessou seus assets. Abortou com
  `SearchBinaryInfo: Shader binary info not found` (0x80000003); o log está
  em `work/shadps4-021/diagnostico-stdout.log` neste workspace.
- É um teste de homebrew, não execução de jogo comercial; sem comprovação de
  vídeo, áudio, gameplay ou funcionamento no Deck. A causa exata do erro de
  shader ainda requer investigação.
