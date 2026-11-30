# Piloto DMC3 Special Edition (PAL) — plano, não execução

## Identidade e limite

- Alvo futuro: *Devil May Cry 3 Special Edition*, PAL, `SLES_541.86`.
- Este documento não autoriza obtenção de jogo, ISO, ROM, BIOS, chave ou firmware. Nenhum arquivo do jogo foi baixado, lido ou executado para escrevê-lo.
- Estado no Native Engine: `EM_ENGENHARIA`. Não há build, medição, instalação ou certificado para DMC3.

## O que as fontes permitem afirmar (consulta em 30/11/2026)

### ps2-native-recomp

O projeto se apresenta como recompilador estático ainda inicial: sua lista pública “What runs” é baseada em discos reais, limitada ao trecho efetivamente testado e admite telas pretas, travamentos, áudio ausente e imagem incorreta fora dos casos cobertos. A lista tem uma entrada para o primeiro *Devil May Cry* — início até a Mission 1, cerca de 50 FPS, sem lutas/saves/fases posteriores testados — mas a busca por “Devil May Cry 3” e “DMC3” na mesma lista não retornou entrada. Isso **não** prova incompatibilidade; apenas significa que não há validação pública de DMC3 PAL a usar como evidência de port.

O rastreador público foi consultado com a busca `DMC3` em 30/11/2026 e não produziu item acessível pelo índice público. Portanto, nenhum issue foi convertido em alegação de compatibilidade. O piloto deverá abrir evidência nova e reproduzível se o dono autorizar o teste.

Fontes: [README e “What runs” do ps2-native-recomp](https://github.com/exoteric33/ps2-native-recomp/blob/main/README.md) · [consulta de issues DMC3](https://github.com/exoteric33/ps2-native-recomp/issues?q=is%3Aissue%20DMC3).

### PS2Recomp

O PS2Recomp de `ran-j` é uma ferramenta experimental de ELF→C++/runtime, não uma lista de jogos validados. O README não traz ocorrência de Devil May Cry e explicita em suas limitações que VU/GS têm desempenho muito ruim, a emulação de hardware é parcial e diversos caminhos ainda são stubs. Para um ELF sem símbolos, a própria ferramenta pede mapa de funções gerado no Ghidra e ligações por endereço específicas àquela build; endereços não são portáveis entre regiões/revisões. Assim, não há suporte comprovado para `SLES_541.86` e não é seguro reutilizar endereço/patch de outra edição.

Fontes: [README do PS2Recomp](https://github.com/ran-j/PS2Recomp/blob/main/README.md) · [consulta de issues DMC3](https://github.com/ran-j/PS2Recomp/issues?q=is%3Aissue%20DMC3).

### Trabalho comunitário relacionado

- [dmc3-decomp](https://github.com/WadeWinningWilson/dmc3-decomp) é uma descompilação PS2 em andamento, declaradamente **não** um port de PC. O quadro publicado menciona `SLES_530.38` (Dante's Awakening PAL), não `SLES_541.86`; logo não serve como build nem como identidade da edição alvo.
- [Devil-may-cry-3-recomp](https://github.com/sindufha/Devil-may-cry-3-recomp) é recompilação experimental de **PC para Android ARM64**, exigindo `dmc3se.exe` e dados de PC. Não aceita nem valida a edição PS2 PAL e não é candidato de instalação no Deck nesta etapa. O projeto declara campanha, combinações de personagem/modo e outras GPUs não verificadas.

## Problemas conhecidos que viram casos de teste, não conclusões sobre um port nativo

1. A configuração comunitária de emulação identifica `SLES-54186`, mas registra que D3D rende pior que OpenGL, há lentidão no menu de pausa em upscale alto, portas da Mission 18 podem exigir EE Round Mode, HPO alinha bloom e TC Offset corrige uma linha em FMV. São observações de PCSX2/configuração, não defeitos provados de PS2Recomp ou ps2-native-recomp. Elas entram como regressões visuais/funcionais prioritárias. [Fonte](https://github.com/Zombeaver/PCSX2-Configs/blob/master/RemoteIndex.xml)
2. A documentação do recompilador Android/PC relata telas em branco/sessões que param conforme GPU/driver/resolução, áudio/música/efeitos ausentes quando os dados não estão íntegros e FPS de gameplay menor que o menu. O release mais recente ainda informa gargalo não resolvido no primeiro chefe. Esses achados pertencem à versão PC→Android, não são transferíveis automaticamente ao PS2 PAL; justificam medir cena, áudio, save e GPU separadamente. [Troubleshooting](https://github.com/sindufha/Devil-may-cry-3-recomp/blob/main/docs/TROUBLESHOOTING.md) · [releases](https://github.com/sindufha/Devil-may-cry-3-recomp/releases)

## Plano de teste, condicionado a mídia autorizada pelo dono

1. **Identificação sem cópia.** Registrar serial `SLES_541.86`, hash do ELF e hash da mídia fornecida localmente, língua/dublagem e procedência. Recusar qualquer divergência sem criar inferência a partir de `SLES_530.38`, SLUS ou PC.
2. **Análise estática.** Em cópia de trabalho autorizada: inventariar ELF, módulos IRX, VU, formatos de filme/áudio e chamadas de I/O. Para PS2Recomp, gerar mapa pelo Ghidra e TOML dessa exata build; toda ligação por endereço fica versionada pelo hash.
3. **Builds isolados.** Executar somente ferramentas compiladas/localmente autorizadas no WSL; guardar comando, versão, perfil, stdout/stderr e hash dos artefatos. Falha de stub/VU/GS é bloqueio, nunca substituída por retorno fictício.
4. **Smoke test.** Cold boot → menu → New Game → Mission 1, com controles, áudio/música/efeitos, save/load e idioma/dublagem do disco observados. Menu não conta como gameplay.
5. **Regressões DMC3.** Testar pausa em resolução nativa e alta; bloom/HUD; FMVs; Mission 18 e suas portas; luta com efeitos; troca de personagem/modo e save que libera Vergil. Registrar exatamente cena, save, configuração, backend e resultado.
6. **Desempenho e comparação.** Na mesma cena e hardware, coletar FPS médio, 1%/0,1% lows, p99 de frametime e stutters, mais temperatura/consumo. Comparar contra a referência autorizada; não usar screenshots isolados, menu ou fps de outra plataforma.
7. **Gate.** Só solicitar `CERTIFICADO` depois de evidências obrigatórias, campanha/caminhos definidos pelo gate e preservação de saves, controles e tradução/dublagem. Até lá o projeto permanece bloqueado/em engenharia e não expõe “Jogar”.

## Resultado atual

Há um plano reproduzível e uma lista de hipóteses a validar, mas zero evidência de execução de `SLES_541.86`. Não iniciar download, não instalar e não certificar.
