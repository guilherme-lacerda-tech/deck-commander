# Fase 0 — Inventário de ferramentas do piloto GoW1

**Estado:** CONCLUÍDO PARA SELEÇÃO. Isto é inventário e decisão de entrada,
não prova de uma melhoria visual, sonora ou de desempenho.

**Data da verificação:** 03/12/2026.  Todas as ferramentas abaixo serão
instaladas em ambiente isolado no Acer/WSL; nenhuma roda no Steam Deck durante
o processamento. O Deck é somente o alvo de validação e reprodução.

**Regra de versão:** os identificadores abaixo são o snapshot remoto observado
nesta data. O bootstrap da fase seguinte fará checkout por SHA, registrará o
SHA-256 do binário/peso obtido e falhará se divergir. "HEAD" nunca será usado
na execução.

## Regras de admissão

- O disco autorizado nunca é escrito. Extrações, dumps, modelos e áudios vão
  para `staging/`, com SHA-256, origem e ferramenta/versão no manifesto.
- Um modelo neural só entra no pipeline após a licença dos **pesos** ser
  registrada além da licença do código. Saída sintética não substitui detalhe
  que não exista no original: rosto, texto, símbolo e logotipo ficam fora da
  automação.
- Texturas de cor e alfa são tratadas como imagens diferentes. Normal/roughness
  não são upscalados como cor; são gerados/avaliados separadamente. Todas as
  imagens com transparência, UI e costuras UV exigem inspeção humana.
- O contrato de saída inicial é o pack PCSX2: nomes de hash preservados, PNG
  (ou DDS somente após medição) em `replacements/`. O runtime candidato declara
  compatibilidade com esse contrato. Isso não autoriza modificar o executável.

## A. Texturas

| Ferramenta | Versão fixada / licença / link | Windows/WSL e execução | VRAM estimada no Nitro 6 GB | Qualidade e limitações para PS2 | Decisão |
|---|---|---|---|---|---|
| Real-ESRGAN | `v0.3.0`, ref `a4abfb2979a7bbff3f69f58f58ae324608821e27`, BSD-3-Clause, [upstream](https://github.com/xinntao/Real-ESRGAN) | Windows e WSL; PyTorch/CUDA ou binário NCNN/Vulkan; também CPU, porém lento | 2–5 GB para tile 256–512 no `x4plus`; tile determina o teto | Restauração conservadora geral; não conhece materiais do jogo e pode alucinar grãos/letras. Preserva alfa somente se processado em rota própria. | **SELECIONADO**, ponto de partida reproduzível 4×, sem face enhancement. |
| chaiNNer | ref `f223edb6abaef9ba0343e025270c92bca7a5ffdf`, GPL-3.0, [upstream](https://github.com/chaiNNer-org/chaiNNer) | Windows e Linux/WSL; PyTorch, ONNX, NCNN ou TensorRT; CPU possível | Depende do backend/modelo; tiled processing reduz pico | Orquestrador visual forte, inclusive tiles; não é o algoritmo de melhoria. Seu fluxo GUI não é por si só reprodutível em CI. | **NÃO É DEPENDÊNCIA DE PRODUÇÃO**; pode ser usado para experimento visual. O pipeline final será Python versionado. |
| 4x-UltraSharp | pesos comunitários, sem repositório/licença canônica verificável nesta pesquisa | Normalmente PyTorch/NCNN; Windows/WSL | semelhante ao ESRGAN, 2–5 GB com tiles | Frequentemente nítido, mas exagera halos e sua proveniência/licença não está suficientemente documentada. | **REJEITADO PARA O PILOTO** até haver origem, hash e licença de pesos verificáveis. |
| 4xHDCube | pesos comunitários, sem publicação/licença canônica verificável nesta pesquisa | backends ESRGAN compatíveis | 2–5 GB com tiles | Prometido para arte/jogos, mas sem garantia de preservação de alfa, normal ou costuras. | **REJEITADO PARA O PILOTO** pelo mesmo motivo de proveniência. |
| NMKD/ESRGAN | coleção/modelos distribuídos por terceiros; licença varia por peso | Windows/WSL conforme backend | 2–5 GB com tiles | Não é uma única ferramenta ou licença. | **NÃO ADMITIR POR NOME**; avaliar somente um peso com URL, SHA-256 e licença individual. |
| SwinIR | tag `v0.0`, ref `6545850fbf8df298df73d81f3e8cba638787c8bd`, Apache-2.0, [upstream](https://github.com/JingyunLiang/SwinIR) | Windows/WSL; PyTorch GPU ou CPU | 4–6+ GB; transformer exige tiles menores que ESRGAN | Boa referência de restauração; mais lento, e pode suavizar detalhes de baixa resolução. | **CONTROLE A/B**, não padrão inicial. |
| HAT | ref `1638a9a822581657811867bf670717f8371fc3e5`, Apache-2.0, [upstream](https://github.com/XPixelGroup/HAT) | Windows/WSL; PyTorch, GPU recomendada | 5–6+ GB mesmo com tile conservador | Alta qualidade em benchmarks, mas custo elevado e risco de costuras/tempo inviável em lote. | **CONTROLE A/B LIMITADO** para uma textura de cenário, nunca batch inicial. |
| Texture++ | nenhuma ferramenta open-source canônica, mantida e licenciada com esse nome foi localizada | — | — | O nome aparece em discussões, não como base reproduzível verificável. | **CONSTRUIR NÃO NECESSÁRIO AGORA**: Real-ESRGAN + manifesto cobre o piloto. Registrar nova busca antes de alegar inexistência definitiva. |
| `god_of_war_browser` (ex-`god_of_war_tools`) | ref `1bfc55c0172e67c48c8e941c495333f583c721a0`; sem licença declarada no upstream (API GitHub retornou 404 para licença); [upstream](https://github.com/mogaika/god_of_war_browser) | Windows via binário; WSL por build/Mono conforme dependências | CPU, sem GPU | Extrai WAD de GoW1/2; é a alternativa existente ao extrator próprio. Formatos específicos ainda precisam ser validados em cópia. | **SELECIONADO SOMENTE PARA AVALIAÇÃO LOCAL**. Não redistribuir nem construir extrator enquanto ele produzir amostras e hashes corretos. |
| PCSX2 | ref `63e6dfbd93a74aa02a5a468ee91defc005fc3d17`, GPL-3.0, [upstream](https://github.com/PCSX2/pcsx2) | Windows/Linux; GPU AMD/NVIDIA; CPU também | VRAM da cena; dumps consomem sobretudo disco | Faz dump e replacement por hash. Há utilitário oficial para escala de alfa, sinal de que alfa exige cuidado. | **SELECIONADO COMO ORÁCULO DE FORMATO**, não como destino da entrega. |

### Perfil aprovado para a primeira amostra de textura

Real-ESRGAN `x4plus`, CUDA, `tile=256`, `tile_pad=16`, escala 4×, sem
face-enhance e com seed/não-determinismo registrados. O tile reduz o pico de
VRAM; antes de um lote, cada tipo (cor, alfa, UI, normal) passa por teste de
costura e comparador pixel/alpha. A estimativa não é promessa: será medida no
Acer com `nvidia-smi` durante a Fase 1.

## B. Áudio

| Ferramenta | Versão / licença / link | Windows/WSL e execução | VRAM estimada | Qualidade e limitações | Decisão |
|---|---|---|---|---|---|
| UniverSR | `v0.1.5`, ref `d8636623fe0c0704296239c1d3d3c5b911ecb2e0`; código MIT; pesos CC-BY-4.0, [código](https://github.com/woongzip1/UniverSR), [pesos](https://huggingface.co/woongzip1/universr-audio) | Windows/WSL; PyTorch, CUDA recomendada; CPU possível e lenta | ainda a medir; processar em trechos curtos para caber em 6 GB | 8/12/16/24 kHz para 48 kHz, fala/música/efeito. Reconstrói banda alta inferida: não pode ser tratada como áudio historicamente idêntico. | **SELECIONADO PARA UMA AMOSTRA**, com atribuição CC-BY e ABX/espectrograma. |
| AudioSR | ref `d312fbab9f0e94087d9f2802d03cf184353cc805`, MIT, [upstream](https://github.com/haoheliu/versatile_audio_super_resolution) | Windows/WSL; PyTorch/CUDA; CPU muito lenta | variável, planejar 4–6 GB e chunks | Fallback geral para 48 kHz. Pode falhar quando o corte espectral de entrada difere do treinamento. | **FALLBACK**, só se UniverSR falhar no material extraído. |
| Demucs | `v4`, ref `e976d93ecc3865e5757426930257e200846a520a`, MIT, [upstream](https://github.com/facebookresearch/demucs) | Windows/WSL; GPU recomendada, CPU possível | 3–6 GB em segmentos | Separa stems, não restaura; pode vazar diálogo/efeito ou criar artefatos de separação. | **AUXILIAR OPCIONAL**: apenas separar para processar, nunca inventar fala. |
| FFmpeg | ref `979c397ce79b02448f1b6976cf981f6e70fa96d0`; LGPL-2.1+ (alguns componentes opcionais GPL), [upstream](https://github.com/FFmpeg/FFmpeg) | Windows/WSL, CPU; aceleração opcional | sem necessidade relevante | Inspeção, conversão sem perdas, espectrograma e mux/demux conhecidos; não é restauração neural. | **SELECIONADO** com build LGPL documentado. |
| SoX | ref `42b3557e13e0fe01a83465b672d89faddbe65f49`; GPL-2.0, [upstream](https://github.com/chirlu/sox) | Windows/WSL, CPU | desprezível | Análise, normalização e filtros. Última release é antiga; não será conversor principal. | **AUXILIAR**, somente para teste/referência. |
| Extrator de áudio GoW1 | `god_of_war_browser` existente, mas formato/retorno de áudio ainda não provados | Windows/WSL conforme ferramenta | CPU | Pode extrair arquivos WAD; não há prova ainda de demux e reinjeção de áudio isolado no runtime. | **VALIDAR ANTES DA Fase 2**. Se a extração ou retorno falhar, abrir `BLOCKERS.md`; só então especificar demuxer/muxer próprio. |

Ordem de conservação: efeitos/foley, música e, por último, voz. Cada fonte fica
imutável; resultado neural fica marcado como derivado e não substitui fala ou
texto. A aceitação requer espectrograma, escuta A/B e sincronismo em hardware.

## C. Modelos 3D e materiais

| Ferramenta | Versão / licença / link | Windows/WSL e execução | VRAM estimada | Qualidade e limitações | Decisão |
|---|---|---|---|---|---|
| Blender | ref `dfbc3701b1688afd566b62aa98a0083cb45d4951`, GPL-3.0, [upstream](https://github.com/blender/blender) | Windows e Linux/WSL com GPU; tarefas de malha podem usar CPU | 1–4 GB para piloto simples | Modelagem, UV, rigging, baking e comparação. Não resolve formato proprietário nem preserva rig automaticamente. | **SELECIONADO** para inspeção e protótipo somente após extração comprovada. |
| Materialize | ref `366579fb3bee53bee95b659f0506a415a3ac5c7c`, GPL-3.0, [upstream](https://github.com/BoundingBoxSoftware/Materialize) | Windows; WSL só com GUI/compatibilidade a validar | ~1–2 GB | Produz height/normal/roughness/AO a partir de albedo, mas mapas inferidos não são verdade física. | **AUXILIAR**, sempre revisão manual e sem substituir original automaticamente. |
| ArmorPaint | ref `1a7184ceac92b34e84081ebed2a4ec7f5ddf3d14`; zlib/libpng, [upstream](https://github.com/armory3d/armorpaint) | Windows/Linux; GPU necessária na prática | ~2–4 GB em assets piloto | Pintura PBR em malha; não tem importador de GoW1 nem garante export compatível. | **AUXILIAR**, condicional ao formato de ida/volta. |
| Quixel Mixer | gratuito, mas exige conta/termos Epic; não é open-source | Windows, GPU | 2–4 GB | Material authoring capaz, mas contraria a preferência local/sem conta e dificulta reprodução sem login. | **NÃO ADOTADO**. |
| `god_of_war_browser`/editor comunitário | ferramenta de WAD/asset; [browser](https://github.com/mogaika/god_of_war_browser), [editor](https://github.com/mogaika/god_of_war_editor) | Windows/WSL ainda a validar | CPU | Há sinais de extração/edição WAD de GoW1, mas não há pipeline de modelo SMD/OBJ + retorno ao recompilador comprovado. | **CANDIDATO À INSPEÇÃO**, não promessa de export. |
| Parser/importador de modelo GoW1 | inexistente/provado insuficiente para este runtime | — | — | Sem especificação confirmada de malha, skin, rig e retorno para a recompilação, qualquer "remesh" seria somente visual externo. | **CONSTRUIR SOMENTE NA FASE 3**, após amostra, especificação observada e aprovação de formato. Escopo: parser somente-leitura primeiro; nunca altera colisões/hitboxes. |

Não há autorização técnica para afirmar que um modelo 3D poderá ser injetado no
port atual. A Fase 3 começará por extração **somente leitura**, comparação de
contagens/rig e uma proposta de formato. Se não houver retorno seguro, o
critério "modelo ou material" do piloto será atendido por material opcional
apenas depois de o renderizador aceitar seus mapas — e isso será declarado como
limitação, não chamado de reconstrução de modelo.

## D. Renderização e captura

| Ferramenta | Versão / licença / link | Windows/WSL e execução | VRAM estimada | Uso e limitações | Decisão |
|---|---|---|---|---|---|
| RenderDoc | ref `bc8c3979793f559169c517065b60816983a34ce3`, MIT, [upstream](https://github.com/baldurk/renderdoc) | Windows/Linux; captura OpenGL e Vulkan | overhead dependente da frame, reservar 1–2 GB | Captura draw calls, recursos e shaders. Captura altera timing; não serve para medir FPS final. | **SELECIONADO** para mapa técnico da Fase 4. |
| Vulkan SDK / Headers | headers ref `d277a0a3cda9c682708c93279f0c72cd6b0ae3f3`; Apache-2.0/MIT, [upstream](https://github.com/KhronosGroup/Vulkan-Headers) | Windows/Linux/WSL; SDK e driver Vulkan | sem custo em execução até futura migração | Compilação, validação e headers; não converte OpenGL automaticamente. | **SELECIONADO PARA PLANEJAMENTO**, não para reescrita agora. |
| SPIR-V Tools | `v2026.4`, ref `ce1291d6b94ff29a7421c8bb9a67c3c2bc224f79`, Apache-2.0, [upstream](https://github.com/KhronosGroup/SPIRV-Tools) | Windows/Linux/WSL; CPU | desprezível | Valida/otimiza/disassembla SPIR-V; útil somente após haver shaders Vulkan. | **CATALOGADO PARA FASE FUTURA**. |
| glslang / shaderc | glslang ref `d1af4663be4afac702c852479b233a93272165b9`, licenças BSD-style por componente; shaderc ref `f2b6a3c29947cc265ec8792768fcb3a56e50dd2d`, Apache-2.0; [glslang](https://github.com/KhronosGroup/glslang), [shaderc](https://github.com/google/shaderc) | Windows/Linux/WSL; CPU | desprezível | Compilação GLSL/HLSL→SPIR-V. Não traduz automaticamente semântica de renderizador PS2/OpenGL. | **CATALOGADO PARA FASE FUTURA**; preservar avisos de todos os componentes do glslang. |
| PCSX2 + RenderDoc | PCSX2 GPL-3.0 e RenderDoc MIT | Windows/Linux; GPU | overhead de captura | Referência de frame/dump do original emulado; não prova que a recompilação tem as mesmas chamadas. | **SELECIONADO COMO REFERÊNCIA**. |

O port atual usa OpenGL. Vulkan é objetivo de longo prazo, separado e sem início
de implementação nesta fase. Antes dele, a Fase 4 entregará capturas e mapa:
passos de renderização, draw calls, texturas, estados de blending/profundidade,
shaders e discrepâncias frente ao PCSX2.

## Compatibilidade e decisão de orquestração

O pack de texturas PCSX2 é o contrato de compatibilidade para o piloto. A
documentação do candidato informa que usa o dump do PCSX2 para os nomes, e o
PCSX2 possui suporte próprio a dump/replacement e tratamento específico de
alfa. Não será inventado outro formato nesta fase.

**Orquestrador escolhido: CONSTRUIR pipeline Python.** chaiNNer é útil para
experimentação manual, mas não fornece, por si só, fila idempotente, hash de
entrada/saída, checkpoint, manifesto, rollback nem execução reproduzível sem
interação. O código será iniciado **apenas após este documento** e terá:

1. staging imutável por SHA-256;
2. manifest JSON por ativo, modelo, hash de peso, parâmetros, tile e data;
3. fila com retomada sem sobrescrita;
4. aprovação manual obrigatória para UI, alfa, normal e qualquer asset com
   texto/rosto/símbolo; e
5. publicação atômica de um pack opcional, com rollback por remoção do pack.

## Fontes verificadas

- [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN), [chaiNNer](https://github.com/chaiNNer-org/chaiNNer), [SwinIR](https://github.com/JingyunLiang/SwinIR) e [HAT](https://github.com/XPixelGroup/HAT).
- [Ferramentas WAD de God of War](https://github.com/mogaika/god_of_war_browser), [PCSX2 texture replacement](https://github.com/PCSX2/pcsx2/blob/master/pcsx2/GS/Renderers/HW/GSTextureReplacements.cpp) e [documentação de compatibilidade do port](https://github.com/danielalves96/gow-pc-port/blob/main/docs/TEXTURES.md).
- [UniverSR](https://github.com/woongzip1/UniverSR), [modelo UniverSR](https://huggingface.co/woongzip1/universr-audio), [AudioSR](https://github.com/haoheliu/versatile_audio_super_resolution), [Demucs](https://github.com/facebookresearch/demucs) e [FFmpeg](https://github.com/FFmpeg/FFmpeg).
- [Blender](https://github.com/blender/blender), [Materialize](https://github.com/BoundingBoxSoftware/Materialize), [ArmorPaint](https://github.com/armory3d/armorpaint), [RenderDoc](https://github.com/baldurk/renderdoc), [Vulkan Headers](https://github.com/KhronosGroup/Vulkan-Headers) e [SPIR-V Tools](https://github.com/KhronosGroup/SPIRV-Tools).
