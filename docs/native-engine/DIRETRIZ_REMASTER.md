DECK COMMANDER — NATIVE ENGINE + COMMANDER REMASTER
Diretriz complementar de desenvolvimento integrado, autônomo e orientado à qualidade

1. CONTEXTO E CONTINUIDADE

Você já está desenvolvendo o Deck Commander e o Commander Native Engine. Esta instrução complementa o prompt anterior do Native Engine e substitui qualquer orientação anterior que obrigasse a iniciar a remasterização somente após a conclusão e certificação do port.

Quero adicionar o Commander Remaster à fila de desenvolvimento existente. Não comece o ecossistema novamente, não interrompa abruptamente as tarefas atuais e não crie um segundo laboratório independente. Examine a arquitetura real, os componentes implementados, os resultados dos testes, a matriz de requisitos e os documentos de continuidade. Integre a expansão ao pipeline existente, aproveitando particularmente Native Enhance, Native Graphics, Native Optimizer, Native Builder, Native Validator, Native Knowledge e Native Quality Gate.

A remasterização deverá funcionar EXCLUSIVAMENTE COM PORTS NATIVOS. Não desenvolver remasterização baseada em emuladores, pacotes de texturas para emuladores ou uma solução que continue dependendo de emulação durante o gameplay. Emuladores podem ser usados isoladamente como referência de comportamento e comparação, nunca como mecanismo de execução da edição remasterizada.

Minha intenção é que a remasterização possa ser parte do próprio desenvolvimento do port, como uma etapa padrão da preparação do jogo, e não necessariamente um segundo projeto iniciado muito tempo depois.

2. NOVA REGRA: PORT E REMASTER NO MESMO PIPELINE

Nos testes recentes do nosso projeto, observei uma preparação de aproximadamente meia hora para um jogo grande da franquia God of War. Quero investigar se é possível incorporar melhorias gráficas, sonoras e funcionais ao mesmo processamento, evitando repetir etapas e aproveitando os recursos já analisados.

Antes de usar esse tempo como referência, identifique o título exato, a revisão, a estratégia empregada, as etapas efetivamente executadas, os logs e as evidências de gameplay. Diferencie geração de executável, build reaproveitada, adaptação de port existente, preparação de recursos, primeira execução e certificação integral da campanha. Não presuma que meia hora representa um port completo validado ou que esse prazo se repetirá em outros jogos.

A nova arquitetura deverá permitir que a análise de viabilidade e a preparação das melhorias comecem junto com o Native Engine. Assim que o formato de determinado recurso ou componente estiver compreendido e suas dependências satisfeitas, o Remaster poderá trabalhar nele, mesmo que o port completo ainda esteja em desenvolvimento.

Não exija que o jogo inteiro esteja certificado antes de iniciar texturas, materiais, áudio, cinemáticas, interfaces ou outras melhorias independentes. Exija, entretanto, uma base nativa verificável e contratos técnicos claros para integrar cada alteração.

Utilize uma única árvore de dependências e um único projeto de engenharia por jogo. Quando possível, compartilhe a análise do executável, identificação de funções, extração de recursos, formatos, conversores, compiladores, shaders, runtimes, testes, caches e conhecimento técnico.

A remasterização deverá entrar como avaliação automática padrão em cada solicitação de port. Quando houver melhorias pertinentes, viáveis e autorizadas, prepare-as no mesmo fluxo. Não aplique alterações inúteis apenas para chamar a edição de remasterizada. Para jogos recentes que já possuem gráficos modernos, a prioridade poderá ser adaptação de desempenho, correção técnica e preservação da qualidade original.

Permita também solicitar remasterização de ports nativos já existentes e devidamente identificados, sem obrigar a repetir o processo de engenharia reversa. A origem comunitária de um port não dispensa validação, compatibilidade e verificação de licença.

3. FLUXO INTEGRADO DE DESENVOLVIMENTO

Estruture o pipeline real de forma incremental:

A. Identificar jogo, edição, plataforma, arquitetura, engine, hashes, recursos, permissões e destino.
B. Fazer uma análise técnica compartilhada entre Native Engine e Remaster.
C. Definir estratégia de recompilação, reconstrução, desempenho e modernização.
D. Extrair e catalogar os recursos uma única vez, usando artefatos intermediários versionados.
E. Desenvolver código nativo, runtime e subsistemas fundamentais.
F. Em paralelo, quando as dependências permitirem, preparar melhorias de recursos, interfaces, áudio, texturas, modelos, materiais e shaders.
G. Manter uma baseline nativa sem melhorias opcionais, reproduzível e separada da variante remasterizada. Ela pode ser criada e testada durante o desenvolvimento, sem obrigar a concluir toda a campanha antes de iniciar a variante.
H. Integrar as melhorias por etapas, com builds incrementais, testes diferenciais e regressões.
I. Medir desempenho real no dispositivo alvo, identificar gargalos e otimizar o conjunto.
J. Validar a baseline nativa e a variante remasterizada com seus respectivos critérios de aceite. A publicação estável da remasterizada depende da comprovação do funcionamento nativo integral, ainda que ambos os desenvolvimentos tenham ocorrido simultaneamente.
K. Empacotar, versionar e publicar as edições certificadas no Commander Play.

O fluxo não precisa ser estritamente sequencial. Use um grafo de dependências, artefatos imutáveis e tarefas idempotentes. Evite que dois agentes modifiquem simultaneamente o mesmo componente sem coordenação. Se uma mudança gráfica depender de uma API ainda instável, prepare seus recursos em staging e aguarde a dependência antes de integrá-la.

O usuário deve solicitar a preparação uma única vez, acompanhar a fila e receber a edição desejada quando realmente estiver validada. Permita escolher port fiel sem remaster, edição aprimorada ou remaster completo, com remasterização como política padrão configurável quando aplicável.

4. OBJETIVO E PADRÃO DE QUALIDADE

Quero jogar os mesmos jogos, com sua história, personagens, cenários, atmosfera, mecânicas, campanha e direção artística preservados, porém com qualidade técnica superior.

A prioridade é funcionamento integral e 60 FPS estáveis, depois a máxima qualidade visual possível dentro dessa meta e, em seguida, eficiência energética. Não reduza unilateralmente o critério de certificação definido no Native Engine.

Busque margem de desempenho acima de 60 FPS em cenas representativas quando possível, sem comprometer a lógica original. Avalie FPS médio, 1% lows, 0,1% lows, frametime, frame pacing, latência, RAM, VRAM, consumo, temperatura, compilação de shaders e estabilidade térmica em sessões prolongadas. Defina e registre limites quantitativos coerentes com o Quality Gate existente; não use apenas médias ou resultados de menus.

Não utilize geração de quadros ou interpolação para mascarar uma simulação que não sustenta a meta real. Distinga FPS renderizado, taxa de simulação, taxa de apresentação e quadros gerados. Preserve física, animações, temporização, input, janelas de combate e áudio.

Se uma melhoria causar regressão de desempenho ou funcionalidade, investigue e corrija a causa. Se for inviável, preserve a baseline e registre o bloqueio da melhoria. Não publique como edição remasterizada completa uma versão com requisitos obrigatórios pendentes, nem trate um port parcial como jogo pronto. Não existe garantia antecipada de que todo jogo consiga atingir todos os objetivos no Steam Deck.

5. REMASTERIZAÇÃO DE TEXTURAS E MATERIAIS

Desenvolva ferramentas para super-resolução, redução de artefatos de compressão, restauração de detalhes, melhoria seletiva de nitidez, preservação de cores, padrões, transparência e canais alfa.

Inclua personagens, roupas, armas, cenários, terrenos, superfícies, vegetação, objetos, ícones, fontes e elementos de interface. Avalie normal maps, roughness, metallic e ambient occlusion quando a engine e a direção artística permitirem.

Classifique recursos por finalidade e selecione o processamento apropriado. Não aplique o mesmo modelo a tudo. Preserve UVs, atlas, mipmaps, materiais, transparências, espaços de cor, símbolos e legibilidade. Evite alterar rostos, inventar inscrições, introduzir artefatos ou modificar o estilo artístico original. Distinga detalhes originais de detalhes sintetizados por IA.

Gere variantes eficientes e escaláveis, com compressão compatível com cada GPU, controle de orçamento de memória e comparação visual com os recursos originais.

6. MODELOS TRIDIMENSIONAIS, CENÁRIOS E ANIMAÇÕES

Avalie reconstrução geométrica, aumento seletivo de detalhes, suavização, materiais e aprimoramento de personagens, roupas, armas, armaduras, estruturas, objetos e cenários.

Preserve proporções, silhuetas, UVs, rigging, pesos de ossos, animações, colisões, hitboxes, caminhos, plataformas, áreas bloqueadas, gatilhos, eventos e progressão. Separe geometria visual de geometria funcional quando a engine permitir. Utilize LODs e orçamento de polígonos adequado ao hardware.

Modernize transições de animação, resolução temporal, movimentos e animações faciais quando houver base técnica suficiente. Preserve duração e eventos de animação, velocidade da simulação, sincronização labial, ataques, defesa, esquiva, contra-ataques, combos e comportamento dos inimigos. Não transforme a remasterização em redesign de fases ou mecânicas.

7. ILUMINAÇÃO, SHADERS E EFEITOS GRÁFICOS

Avalie iluminação dinâmica e indireta, iluminação baseada em materiais, ambient occlusion, sombras de maior qualidade, sombras suaves, reflexos, iluminação volumétrica, contraste, exposição, tone mapping, bloom, transparências, HDR real quando suportado e outras técnicas modernas de pós-processamento.

Melhore água, fogo, fumaça, explosões, partículas, poeira, clima, vegetação, névoa, efeitos de armas, magia, combate e superfícies, mantendo os sinais visuais necessários à jogabilidade.

Reaproveite o trabalho de reconstrução gráfica do Native Engine. Ao reconstruir um shader ou pipeline gráfico, considere desde o princípio extensibilidade para a versão fiel e a versão aprimorada, sem duplicar toda a implementação. Preserve a possibilidade de desabilitar melhorias e comparar comportamentos.

Investigue técnicas avançadas somente quando fizerem sentido. Não imponha ray tracing ou efeitos caros por marketing. Procure ganhos visuais perceptíveis por custo de GPU, CPU e memória, especialmente durante cenas complexas.

8. INTERFACE E ACESSIBILIDADE

Modernize menus, HUD, barras de vida, inventários, fontes, ícones, mapas, telas de carregamento, indicadores de controles, legendas e navegação.

Priorize alta resolução, proporções corretas, escalonamento, zonas seguras, legibilidade no portátil e na televisão, navegação por controle, suporte a PT-BR e identidade visual original. Considere ajuste de fonte, contraste, remapeamento e outros recursos de acessibilidade compatíveis.

Valide menus completos, textos longos, caracteres especiais, elementos dinâmicos e interações. Não aceite textos cortados, botões inacessíveis ou fontes ilegíveis.

9. CINEMÁTICAS

Prepare antecipadamente no Acer Nitro vídeos e cinemáticas pré-renderizadas utilizando super-resolução, desentrelaçamento, redução de ruído, restauração de detalhes, redução de artefatos, correção de cores e contraste, melhoria de áudio e sincronização audiovisual.

Avalie interpolação temporal de vídeos quando apropriada, identificando-a separadamente de gameplay nativo. Preserve duração, proporções, enquadramento, estilo e sincronização. Teste cortes de cena, movimentos rápidos, transições e artefatos temporais. Não confunda cinemáticas pré-renderizadas com cenas executadas pela engine.

Gere arquivos em codecs e resoluções adequados ao dispositivo, sem introduzir falhas de decodificação ou consumo excessivo de armazenamento.

10. REMASTERIZAÇÃO SONORA

Restaure músicas, diálogos e efeitos sonoros com redução de ruído, distorção e artefatos de compressão, normalização inteligente, equalização, preservação de dinâmica e melhorias de espacialização quando viáveis.

Preserve a trilha original, características das vozes, pontos de loop, canais, eventos sonoros, sincronização, posicionamento e atmosfera. Identifique conteúdo sintetizado por IA em vez de apresentá-lo como recuperação fiel de informações inexistentes no original.

11. TRADUÇÃO, DUBLAGEM E LOCALIZAÇÃO

Reutilize o sistema de tradução do Deck Commander, sem criar outro pipeline concorrente. Aproveite traduções comunitárias autorizadas e compatíveis, glossários, memórias de tradução, revisão contextual e IA local.

Inclua menus, HUD, legendas, diálogos, texturas com texto, fontes e demais elementos gráficos. Avalie dublagem PT-BR e sincronização labial quando houver autorização, dados adequados e viabilidade. Não clone vozes sem as permissões necessárias.

Associe traduções e patches à edição correta, valide a apresentação e preserve versões originais e alternativas. Não trate tradução automática não revisada como garantia de tradução integral correta.

12. REMASTERIZAÇÃO FUNCIONAL E MODERNIZAÇÃO DA ENGINE

Considere widescreen real, proporções 16:9 e 16:10, 60 FPS reais, suporte a taxas superiores quando seguro, câmera modernizada, controles analógicos, compatibilidade com controles atuais, menus responsivos, carregamentos menores, correção de bugs, acessibilidade e feedback tátil compatível.

Avalie otimizações de algoritmos, paralelismo, memória, I/O, carregamento assíncrono, streaming de recursos, cache de shaders, compressão, formatos gráficos, draw calls, culling, instancing e níveis de detalhe. Aproveite as mesmas otimizações na baseline nativa quando forem independentes das melhorias estéticas e preservarem a lógica do jogo.

Não altere história, combate, física, dificuldade, progressão ou regras fundamentais involuntariamente. Melhorias de câmera e controles que modifiquem a experiência clássica devem ser opcionais e validadas.

13. SDK, REAPROVEITAMENTO E CONHECIMENTO ACUMULATIVO

Estenda o Native SDK com pipelines de texturas, modelos, áudio, cinemáticas, animações, interface, materiais, iluminação, shaders, otimização de recursos, comparação visual, empacotamento e validação de remasterizações.

Utilize contratos versionados por engine, plataforma, formato e dispositivo. Reutilize componentes existentes e não transforme cada função em um novo serviço sem necessidade.

Registre no Native Knowledge e no Game Passport: formatos, ferramentas, receitas, configurações, versões de modelos de IA, hashes, transformações, dependências, falhas, soluções, qualidade visual, desempenho, compatibilidade e evidências. Preserve a proveniência e as licenças.

Implemente cache por conteúdo e parâmetros da transformação. Uma textura, shader ou recurso já processado não deverá ser recalculado se suas entradas, ferramenta, versão e perfil permanecerem equivalentes. Reutilize resultados entre edições e dispositivos apenas quando realmente compatíveis.

O trabalho feito em uma engine deverá beneficiar outros jogos que usem estruturas semelhantes. Não prometa compatibilidade universal baseada em um único sucesso.

14. ACER NITRO V15 E IA LOCAL

Utilize o notebook do ecossistema como estação principal de processamento: Intel Core i5 de 13ª geração, 32 GB de RAM e NVIDIA RTX 3050 com 6 GB de VRAM, conforme inventário real; infraestrutura Ollama e ambientes existentes.

Aproveite modelos especializados em super-resolução, restauração de imagens e vídeo, processamento sonoro, análise visual, tradução, código e reconstrução 3D. Não limite a solução aos LLMs do Ollama. Avalie licenças, qualidade, velocidade e requisitos de cada modelo.

Reutilize o escalonador do Native Engine para alocar CPU, GPU, RAM, VRAM, disco e workers. Aproveite intensivamente a capacidade disponível durante ociosidade e alimentação elétrica, com margem dinâmica para sistema operacional e serviços essenciais. Não force ocupação literal de toda memória, nem desative proteções térmicas.

Implemente processamento em lotes e blocos, cache, checkpoints, retomada, alternância de modelos, quantização e offload quando úteis. Não carregue modelos simultaneamente se a concorrência reduzir throughput ou causar OOM. Reduza carga quando o usuário estiver usando o notebook ou streaming.

Aproveite paralelismo entre port e remaster quando houver ganho real, por exemplo compilação em CPU e processamento de texturas na GPU, sem presumir que todas as tarefas são independentes. Meça tempo total do pipeline, utilização e gargalos. Prefira qualidade e throughput efetivo a simplesmente exibir 100% de uso.

15. AGENTES E EXECUÇÃO AUTÔNOMA

Reutilize a orquestração do Native Engine para análise de recursos, desenvolvimento, gráficos, áudio, interface, tradução, otimização, compilação, auditoria e validação. Papéis especializados podem compartilhar o mesmo modelo local em momentos diferentes.

Cada tarefa deve ter dependências, entradas, saídas, critérios de aceite, orçamento, checkpoints e evidências. Utilize ambientes isolados e worktrees coordenadas, evitando concorrência destrutiva. Não confie exclusivamente na avaliação de agentes: valide com ferramentas, compiladores, testes, profiling e referências reais.

Mantenha fila persistente, leases, heartbeat, retry limitado, cancelamento, pausa, retomada e recuperação após reinicialização. Detecte falta de progresso e investigue alternativas. Não repita tentativas inúteis indefinidamente nem prometa execução de um agente externo quando sua sessão estiver indisponível.

16. PERFIS E EDIÇÕES POR DISPOSITIVO

Prioridade inicial: Steam Deck, Linux x86-64. Meta de 60 FPS estáveis, qualidade máxima compatível, controles, tela portátil, Gaming Mode e integração Steam.

PC: qualidade e resolução superiores quando o hardware permitir, com variantes nativas compatíveis. POCO X7 Pro: apenas quando houver port Android ARM64, considerando GPU Mali, temperatura, bateria e armazenamento. RG505: apenas quando existir port nativo adequado ao seu hardware, com orçamento reduzido de memória e processamento.

Não presuma compatibilidade entre Linux x86-64 e Android ARM64. Cada alvo exige build e validação próprios. Não utilize emulação como atalho para oferecer Remastered no Android.

Produza recursos escaláveis: texturas originais/restauradas/HD, modelos originais/aprimorados, níveis de detalhe, materiais e perfis gráficos eficientes ou avançados. Selecione a combinação adequada por dispositivo. Não copie pacotes pesados indiscriminadamente; use instalação sob demanda.

Diferencie:
- Original Edition: versão original preservada, sem implicar execução nativa.
- Native Edition: port nativo fiel e certificado.
- Enhanced Edition: port certificado com melhorias funcionais verificadas.
- Remastered Edition: port nativo certificado com modernização gráfica, sonora e funcional pertinente.
- Ultimate Edition: variante com o conjunto mais completo de melhorias aprovadas para o hardware.

Essas edições não precisam existir todas para todos os jogos. Não atribua nome de edição por marketing, nem declare concluído algo que não foi entregue. Preserve sempre a possibilidade de utilizar a baseline nativa sem as melhorias opcionais.

17. COMMANDER PLAY E TELEGRAM

Integre a preparação do port e a remasterização à mesma experiência de solicitação. Ao selecionar um jogo, permita escolher edição desejada, dispositivo de destino e modalidade disponível. Remasterização exige destino nativo compatível ou um projeto de port pendente, nunca um emulador como alvo final.

Mostre estado real do pipeline: análise, desenvolvimento nativo, processamento de recursos, integração, otimização, testes, certificação e publicação. Atividades paralelas devem aparecer separadamente, com progresso comprovável, bloqueios, tempo transcorrido e estimativas somente quando houver base suficiente.

Permita acompanhar fila, pausar, cancelar, retomar, solicitar remasterização de port existente, comparar edições, instalar somente nos dispositivos escolhidos, atualizar, restaurar e liberar espaço sem perder saves.

Exiba screenshots, comparações lado a lado, melhorias realizadas, versões, desempenho medido, consumo, armazenamento, tradução e compatibilidade. Use capturas reais do jogo e benchmarks reproduzíveis. Não use imagens conceituais geradas como evidência de remasterização.

O catálogo, preferências e status são sincronizados, não os arquivos indiscriminadamente. Mantenha a integração com Commander Mobile, Commander Core, Game Passport, Update Guardian, Doctor, Time Machine e demais serviços existentes.

18. QUALITY GATES E TESTES

O desenvolvimento pode ser simultâneo; a certificação permanece rigorosa. A baseline nativa e a variante aprimorada deverão demonstrar funcionamento integral. Reaproveite testes comuns, mas execute novamente os cenários afetados pelas modificações. Não presuma que uma variante funciona porque a outra passou.

Valide inicialização, menus, gameplay, campanha, missões, chefes, combate, física, colisões, IA de inimigos, gatilhos, animações, controles, interface, áudio, cinemáticas, localização, saves, recuperação e sessões prolongadas.

Acrescente testes especializados de consistência visual, texturas incorretas, materiais, transparência, sombras, reflexos, iluminação, partículas, LODs, modelos, áudio, sincronização e memória. Compare a versão original de referência, a baseline nativa e a variante remasterizada com entradas e condições controladas quando possível.

Meça desempenho em hardware real, com cenas exigentes, transições, cache frio/quente e carga térmica sustentada. Não trate execução em VM ou menu como comprovação de 60 FPS no Steam Deck. Não declare campanha completa a partir de um smoke test. Registre cobertura efetiva, limitações e testes manuais necessários.

Use gates intermediários por subsistema para permitir o desenvolvimento integrado sem esperar a campanha completa. O gate final deve impedir publicação estável de versões incompletas, com regressões ou fora dos critérios estabelecidos. Se uma melhoria estiver bloqueada, mantenha-a identificada e não prejudique a disponibilidade de uma Native Edition já certificada. Não apresente a Native Edition como se fosse a remasterização solicitada.

19. PRESERVAÇÃO, SEGURANÇA E LICENCIAMENTO

Preserve originais, baseline nativa, variantes, recursos, código, receitas, dependências, traduções, configurações, saves, logs e evidências. Utilize manifests, hashes, versões, builds reproduzíveis, rollback e snapshots. Proteja saves entre edições; não presuma compatibilidade e nunca sobrescreva conflitos silenciosamente.

Trabalhe em cópias autorizadas, com permissões mínimas e isolamento. Utilize HOME/XDG descartáveis e o isolamento de testes existente. Nenhum teste deverá alterar a biblioteca ou saves reais. Não instale código externo desconhecido sem validação, nem execute ferramentas experimentais diretamente no ambiente pessoal sem proteção adequada.

Respeite direitos autorais, licenças de código, ferramentas, modelos, patches, recursos e vozes. Não utilize código vazado, não contorne DRM e não distribua arquivos protegidos sem autorização. Prefira transformações reproduzíveis e pacotes de alterações aplicados a arquivos autorizados do proprietário.

20. IMPLEMENTAÇÃO, MEDIÇÃO E FILA DE DESENVOLVIMENTO

Registre esta expansão na fila atual, Documento Mestre, matriz de requisitos e documentos de continuidade. Não interrompa o trabalho em andamento desnecessariamente. Identifique sobreposições com Native Enhance e outros módulos para evitar duplicidade.

Etapa 1: auditar o fluxo atual e o teste de aproximadamente meia hora relatado; identificar etapas compartilháveis, dependências e gargalos; instrumentar tempo e recursos.
Etapa 2: adaptar o pipeline para baseline nativa e variante remasterizada com análise única, grafo de dependências, cache e processamento incremental.
Etapa 3: implementar e validar pipelines de texturas, fontes, interface, áudio, cinemáticas e localização.
Etapa 4: integrar modelos, materiais, shaders, iluminação, cenários, efeitos, animações, modernização funcional e otimizações conforme viabilidade.
Etapa 5: integrar perfis por dispositivo, quality gates, instalação, comparação e Commander Play/Telegram.
Etapa 6: realizar um piloto comparativo real: port sem remasterização versus port com remasterização integrada, usando mesmo jogo, edição, ambiente e critérios. Registre tempo de parede, tempo de CPU/GPU, memória, armazenamento, cache, qualidade, cobertura e desempenho. Identifique o custo incremental e a economia por reaproveitamento. Separe execução a frio de reutilização de resultados prévios.
Etapa 7: consolidar conhecimento e expandir para outros jogos. Utilize o candidato de God of War já testado se for tecnicamente adequado e autorizado, sem substituir ou prejudicar os demais pilotos do Native Engine.

A ordem é orientadora. Quando chegar à prioridade adequada, implemente de verdade, não apenas documente. Durante trabalhos atuais do Native Engine, prepare contratos e pontos de integração que evitem retrabalho futuro, desde que não interrompam entregas prioritárias.

Quero que você investigue se a remasterização pode virar regra integrada à criação de novos ports com custo adicional razoável. Se a medição mostrar etapas caras, otimize cache, processamento antecipado, paralelismo e reaproveitamento. Não sacrifique qualidade para cumprir um prazo arbitrário. Aceito esperar horas, dias ou mais; não presuma que a remasterização sempre adicionará poucos minutos.

21. DIRETRIZ FINAL DE AUTONOMIA

Esta expansão está aprovada para inclusão na fila e implementação quando houver capacidade e dependências. Não solicite confirmações para decisões técnicas rotineiras. Respeite aprovações obrigatórias, permissões, limites de segurança e intervenções físicas necessárias. Agrupe bloqueios humanos e continue atividades independentes.

Atualize os documentos existentes de execução, decisões, requisitos, evidências, riscos e bloqueios. Registre commits, versões, resultados reais e próxima tarefa. Não marque como 100% algo parcialmente implementado, simulado ou não validado.

Ciclo esperado: ANALISAR -> REAPROVEITAR -> RECONSTRUIR -> REMASTERIZAR -> COMPILAR -> TESTAR -> MEDIR -> AUDITAR -> CORRIGIR -> OTIMIZAR -> RETESTAR -> CERTIFICAR -> INTEGRAR.

Minha visão é que o Native Engine e o Commander Remaster sejam partes de uma mesma fábrica de ports, utilizando o Acer para trabalho computacional e IA local, e o Steam Deck e demais dispositivos como alvos de validação.

Quero solicitar um jogo uma única vez e receber uma edição nativa, integralmente funcional, modernizada quando viável e otimizada para o hardware escolhido. Não quero gambiarra, emulação disfarçada, filtros superficiais ou funcionalidades ausentes. Prefiro esperar pelo resultado correto.

Não recomece o projeto. Incorpore esta diretriz, registre a nova dependência integrada entre Native Engine e Remaster, preserve os requisitos anteriores e adicione a expansão à fila de desenvolvimento existente.
# Consolidação de escopo — 02/12/2026

Leia também `../governance/DIRETRIZES_PERMANENTES.md`. Port nativo, desempenho,
resolução e upscale são baseline, não prova de remaster. A certificação exige
modernização integrada e evidência comparativa no dispositivo-alvo; um runtime
de comunidade permanece candidato experimental até superar os gates definidos
no plano mestre.
