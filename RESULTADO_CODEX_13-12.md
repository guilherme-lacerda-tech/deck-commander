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

### Continuação PS4 — execução e delegação

- `buffer_compute_roundtrip.elf`, fixture aberta construída localmente, foi
  executada no shadPS4 0.21.0 do notebook. Com readback preciso ativado,
  falhou em `pm4_cmds.h:510 SignalFence: Unreachable code!`; retorno Windows
  0xC0000005. Não é gameplay nem teste físico no Deck.
- Correção C++ para `sceGnmComputeWaitSemaphore` está no checkout isolado
  `work/bbport-gnm`, commit `79f9321`; teste do escritor PM4 e parser passou,
  mas runtime completo e integração em jogo ainda não foram comprovados.
- Resident Evil 4 CUSA33388: transferência concluída; Vault central confirmou
  identidade `7f605275032d5831544abf855aa231cc961933ae2ab0499469cb587f3df77782`
  e autorização, e processador encaminhou para análise com execução não validada.
- Empresa Virtual: tarefa `11ce822e83ed40209de0f4147fe70691` executada em
  Qwen3.5-9B PS4 falhou no oráculo; correção delegada ao PS4-27B na tarefa
  `0b345114e5e348e38a828a9978812a09`. Tarefa de cabeçalho
  `bb961c68a01041d3b055ef17f2bdb3e2` passou no teste inicial com Ollama 7B,
  mas revisão identificou defeitos; não integrar, refação na tarefa
  `a08a0701bf3b4fdcb2e7083b9818325d` com oráculo ampliado.

### Empresa Virtual — rodada de engenharia PS4

- Ollama `qwen2.5-coder:7b`: correção de cabeçalho concluída na tarefa
  `cd9ba430e8904a868367a4789ab3b393`, revista e integrada em `5757cdf`;
  oito testes dirigidos passaram. Uma versão anterior voltou a aparecer como
  alteração concorrente no worktree principal e não deve ser confundida com
  o commit revisado; preservar até coordenação resolver.
- PM4: Qwen3.5-9B e Bonsai 27B no PS4 falharam no oráculo; Ollama 7B
  também falhou até receber diagnóstico específico de ordem das palavras.
  A tarefa `9f4c4053bfa84365b6855fad453cf1ef` passou e foi integrada em
  `eede461`. Suíte dirigida dos analisadores PS4: 28 testes passaram.
- A revisão gratuita na nuvem não produziu resposta: Gemini e dois modelos
  OpenRouter retornaram 429, e o roteador gratuito devolveu resposta vazia.
  Nova revisão local PS4 expirou sem resposta; não são resultados aprovados.
- Os workers de código existentes montam prompt Python e oráculo pytest;
  o patch C++ GNM `79f9321` ainda requer compilação de runtime completo.
  A integração automática entre pedidos de análise de port no Deck e a fila
  de engenharia no PC continua pendente de transporte e contrato seguros.
- Repetição em WSL: `g++ -std=c++23 -Igpu -Igpu/shim -fsyntax-only
  gpu/platform/gnm/gnm_commands.cpp` passou; compilação e execução do teste
  C++ real (`tests/gnm_semaphore_test.cpp` + `gnm_commands.cpp`, com
  `-ffunction-sections -fdata-sections -Wl,--gc-sections`) retornaram 0.
  Binário de teste SHA-256 `2b1e33f0205919347a0e005451622d38e1b22df2f94ca68fcaa5810c03211041`.
  É teste de componente no notebook, não build completo nem gameplay.
- Qwen3.5-9B na PS4 gerou triagem de log integrada em `c0e42a5`, testada
  contra o log real do homebrew. A tarefa oficial Empresa Virtual
  `4b085b32123b401883510e591404663d`, frente `dc-ports`, modelo Ollama 7B,
  está em execução para analisar o pacote EOP que disparou SignalFence;
  a primeira tentativa falhou no oráculo e ainda não foi aprovada.
