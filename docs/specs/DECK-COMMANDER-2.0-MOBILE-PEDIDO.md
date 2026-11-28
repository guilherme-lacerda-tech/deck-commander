# Pedido do dono: 2.0 Commander Mobile, Streaming e Biblioteca sob Demanda (28/11/2026)

segue pro próximo, não para

<pasted_content id="1796">
DECK COMMANDER 2.0 — COMMANDER MOBILE, STREAMING E BIBLIOTECA SOB DEMANDA

Quero ampliar oficialmente o ecossistema do Deck Commander para incluir meu smartphone POCO X7 Pro como dispositivo completo de jogos, integrando emulação local, streaming, biblioteca universal, instalação sob demanda e sincronização segura de progresso.

Esta expansão complementa todos os requisitos anteriores.

Não abandone as atividades atuais e não remova funcionalidades existentes.

Incorpore os novos requisitos ao Documento Mestre e à matriz de requisitos, evitando duplicações.

## 1. Ecossistema oficial

O Deck Commander deverá integrar:

- Steam Deck.
- Anbernic RG505.
- POCO X7 Pro.
- PC.
- Servidor Debian/HomeLab.
- Dispositivos do Modo Família.
- Outros dispositivos futuramente.

Todos deverão compartilhar o mesmo núcleo de gerenciamento, catálogo, conhecimento, filas, metadados, backups e traduções compatíveis.

Cada dispositivo deverá manter sua autonomia local.

O funcionamento de um aparelho não deverá depender desnecessariamente de outro.

## 2. Nova regra fundamental de sincronização

SINCRONIZAR BIBLIOTECAS NÃO SIGNIFICA SINCRONIZAR ARQUIVOS DOS JOGOS.

Essa distinção é obrigatória.

Não quero que todos os jogos presentes no Steam Deck sejam automaticamente copiados para o RG505 ou para o celular.

Não quero que meu celular fique sem armazenamento porque o sistema tentou espelhar toda a biblioteca.

Separe explicitamente:

1. Catálogo e metadados.
2. Instalações físicas.
3. Saves.
4. Save states.
5. Configurações.
6. Traduções.
7. Patches.
8. Histórico.
9. Disponibilidade para streaming.
10. Preferências.

O catálogo deverá ser compartilhado entre todos os dispositivos.

Os arquivos dos jogos deverão ser instalados somente nos destinos selecionados.

No celular, a política padrão obrigatória será instalação sob demanda.

Sincronização integral de arquivos poderá existir como opção explícita, desabilitada por padrão.

Não implemente espelhamento bidirecional indiscriminado dos diretórios de ROMs.

## 3. Catálogo universal

Quero visualizar toda a minha biblioteca independentemente do dispositivo utilizado.

O catálogo deverá informar:

- Nome do jogo.
- Plataforma.
- Edição.
- Região.
- Revisão.
- Hash.
- Capa.
- Descrição.
- Idioma.
- Tradução.
- Tamanho.
- Progresso.
- Horas jogadas.
- Dispositivos onde está instalado.
- Dispositivos compatíveis.
- Disponibilidade para instalação.
- Disponibilidade para streaming.
- Disponibilidade offline.
- Localização dos saves.
- Estado da sincronização.

Um jogo pode estar presente no catálogo sem possuir uma instalação local.

Diferencie claramente os estados:

- No catálogo.
- Disponível para instalação.
- Instalado localmente.
- Instalado em outro dispositivo.
- Disponível para streaming.
- Arquivado.
- Aguardando dispositivo.
- Incompatível.
- Compatibilidade desconhecida.
- Indisponível.

Não confunda a existência de um título no catálogo com a disponibilidade de arquivos autorizados para instalação.

## 4. Commander Mobile — aplicativo Android próprio

Quero um aplicativo Android próprio do Deck Commander.

Não quero depender exclusivamente do Telegram, Daijishō ou de um navegador para utilizar as funcionalidades no celular.

O aplicativo deverá funcionar como uma central de jogos semelhante conceitualmente às experiências da Steam, Xbox Game Pass, launchers de emulação e clientes de streaming.

Ele não deverá ser apenas uma página web empacotada sem integração adequada com o Android.

Avalie a arquitetura mais apropriada, incluindo Kotlin, Jetpack Compose ou outras alternativas fundamentadas.

Priorize:

- Integração nativa com Android.
- Desempenho.
- Segurança.
- Manutenção.
- Interface responsiva.
- Navegação por toque.
- Navegação por controle.
- Funcionamento offline.
- Compatibilidade com tablets e portáteis Android.

O aplicativo não precisa implementar emuladores próprios.

Deverá orquestrar os emuladores existentes, utilizando mecanismos oficiais de integração quando disponíveis.

Aproveite o trabalho desenvolvido para o RG505.

Não crie uma arquitetura completamente independente do restante do Deck Commander.

## 5. Interface do aplicativo

Implemente uma experiência visual de console.

A tela inicial deverá apresentar:

- Continuar jogando.
- Jogos recentes.
- Jogos instalados.
- Biblioteca completa.
- Favoritos.
- Recomendações.
- Downloads ativos.
- Jogos disponíveis para streaming.
- Estado dos dispositivos.

Organize a interface em áreas como:

- Início.
- Biblioteca.
- Descobrir.
- Streaming.
- Downloads.
- Saves.
- Dispositivos.
- Configurações.

Utilize:

- Capas.
- Informações do jogo.
- Categorias.
- Coleções.
- Filtros.
- Busca.
- Indicadores de compatibilidade.
- Indicadores de instalação.
- Progresso de downloads.
- Indicadores de sincronização.
- Navegação em modo retrato e paisagem.

A interface deverá funcionar adequadamente com controle Bluetooth, USB e toque.

Não substitua automaticamente o launcher principal do celular.

O celular deverá continuar funcionando normalmente como smartphone.

## 6. Página individual do jogo

Ao selecionar um jogo, quero visualizar:

- Capa.
- Descrição.
- Plataforma.
- Ano.
- Edição.
- Idioma.
- Tradução.
- Dublagem.
- Tamanho.
- Avaliação.
- Progresso.
- Horas jogadas.
- Conquistas.
- Dispositivos compatíveis.
- Dispositivos onde está instalado.
- Saves disponíveis.
- Disponibilidade para streaming.
- Configurações recomendadas.
- Detonados.
- Cheats compatíveis.
- Histórico.

A interface deverá oferecer somente ações efetivamente disponíveis.

Exemplos:

- Jogar localmente.
- Continuar jogando.
- Baixar e jogar.
- Jogar por streaming.
- Escolher anfitrião.
- Instalar em outro dispositivo.
- Transferir.
- Atualizar.
- Traduzir.
- Sincronizar save.
- Restaurar progresso.
- Liberar espaço.
- Arquivar.
- Ver informações.

Não apresente ações como funcionais quando a integração correspondente não estiver implementada.

## 7. Commander Stream — streaming universal

O streaming deverá ser uma modalidade oficial de execução do Deck Commander.

Não quero que o sistema trate todos os jogos exclusivamente como emulação local.

Para cada jogo, determine as modalidades disponíveis:

- Execução nativa.
- Emulação local.
- Streaming de PC.
- Streaming de Steam Deck, quando suportado.
- Streaming de outros anfitriões compatíveis.

Integre e evolua os componentes existentes:

- Sunshine.
- Moonlight.
- Wake-on-LAN.
- Tailscale.
- Steam Remote Play, quando apropriado.
- Outros mecanismos suportados e fundamentados.

Não implemente um protocolo próprio de streaming se soluções existentes atenderem adequadamente aos requisitos.

Crie uma camada de orquestração que permita controlar o streaming pelo Commander.

## 8. Anfitriões de streaming

Cada anfitrião deverá possuir um perfil com:

- Identificador.
- Nome.
- Estado online/offline.
- Biblioteca instalada.
- Hardware.
- Capacidade gráfica.
- Encoder disponível.
- Conectividade.
- Resoluções suportadas.
- FPS suportados.
- Estado do serviço de streaming.
- Estado de pareamento.
- Disponibilidade.
- Sessão atual.
- Capacidade de Wake-on-LAN.

O sistema deverá identificar qual anfitrião pode executar determinado jogo.

Não considere um anfitrião disponível apenas porque responde a ping.

Verifique o serviço de streaming, o jogo, a configuração e as condições necessárias.

Permita selecionar manualmente o anfitrião.

Quando configurado para isso, recomende automaticamente o anfitrião mais adequado.

## 9. Experiência de streaming

Quero selecionar um jogo no celular e escolher jogar por streaming sem precisar abrir manualmente o Moonlight e navegar novamente até o jogo.

Implemente, quando suportado:

1. Seleção do jogo.
2. Seleção do anfitrião.
3. Verificação de disponibilidade.
4. Wake-on-LAN, quando necessário e configurado.
5. Espera pelo serviço.
6. Verificação da conectividade.
7. Inicialização do jogo.
8. Inicialização do cliente de streaming.
9. Controle da sessão.
10. Reconexão.
11. Encerramento.
12. Sincronização de progresso quando aplicável.

Ao encerrar o streaming, permita retornar à interface do Commander.

Não desligue automaticamente o anfitrião se ele estiver executando outras tarefas ou sendo utilizado.

Não interrompa sessões de outros usuários.

Implemente políticas seguras de encerramento.

## 10. Qualidade do streaming

Crie perfis configuráveis:

- Automático.
- Qualidade máxima.
- Baixa latência.
- Economia de dados.
- Economia de bateria.
- Rede local.
- Rede remota.
- Conexão instável.

Avalie e configure conforme capacidades reais:

- Resolução.
- FPS.
- Bitrate.
- H.264.
- HEVC.
- AV1.
- HDR.
- Latência.
- Perda de pacotes.
- Jitter.
- Capacidade de decodificação do cliente.

Não declare suporte a codecs ou recursos sem detectar compatibilidade.

O POCO X7 Pro, RG505 e Steam Deck deverão possuir perfis próprios.

Evite utilizar dados móveis para streaming pesado sem uma preferência explícita do usuário.

Permita visualizar informações de qualidade da conexão.

Não invente medições.

## 11. Streaming remoto

Quero conseguir acessar os jogos do PC quando estiver fora de casa, caso a conectividade permita.

Utilize mecanismos seguros de acesso remoto, como Tailscale, quando apropriado.

Não exponha interfaces administrativas, ADB, Sunshine ou serviços sensíveis publicamente sem uma arquitetura de segurança adequada e autorização específica.

Considere:

- Pareamento.
- Identidade dos dispositivos.
- ACLs.
- Autenticação.
- Revogação.
- NAT.
- Conectividade direta ou relay.
- Latência.
- Largura de banda.
- Wake-on-LAN remoto.

Valide o funcionamento tanto na rede local quanto em redes distintas.

Não confunda streaming remoto com funcionamento offline.

## 12. Escolha entre instalação local e streaming

O sistema deverá apresentar as modalidades de execução disponíveis para cada jogo.

Exemplo:

God of War: Ghost of Sparta:

- Emular no POCO X7 Pro.
- Emular no RG505.
- Emular no Steam Deck.
- Executar por streaming do PC.

Exemplo:

Red Dead Redemption 2:

- Jogar no PC.
- Executar no Steam Deck quando compatível.
- Streaming para o celular.
- Streaming para o RG505 quando suportado.

Esses exemplos são comportamentos desejados, não afirmações de compatibilidade já comprovada.

O sistema deverá verificar a situação real de cada instalação.

A recomendação deverá considerar:

- Desempenho.
- Qualidade gráfica.
- Espaço disponível.
- Bateria.
- Temperatura.
- Conectividade.
- Latência.
- Tradução.
- Preferência do usuário.
- Disponibilidade offline.

Permita definir a modalidade preferida por jogo e dispositivo.

Não inicie automaticamente um download apenas porque selecionei jogar por streaming.

## 13. Telegram — seleção múltipla de destinos

Altere a experiência de aquisição pelo bot.

Ao pesquisar um jogo e selecionar a edição desejada, quero poder escolher um ou vários destinos.

Exemplo:

[✓] Steam Deck

[ ] RG505

[✓] POCO X7 Pro

[ ] PC

[ ] HomeLab

Somente os dispositivos selecionados deverão receber os arquivos do jogo.

Os demais deverão receber, quando aplicável, apenas a atualização do catálogo.

Permita:

- Selecionar todos os dispositivos compatíveis.
- Desmarcar todos.
- Selecionar individualmente.
- Selecionar uma combinação.
- Alterar o destino.
- Instalar posteriormente.
- Adicionar somente ao catálogo.
- Disponibilizar somente para streaming.

O sistema deverá exibir:

- Compatibilidade do jogo com cada destino.
- Espaço disponível.
- Tamanho estimado da instalação.
- Estado online/offline.
- Existência de instalação anterior.
- Disponibilidade de streaming.

Não obrigue o usuário a baixar o jogo para todos os dispositivos.

Não obrigue o usuário a escolher um dispositivo incompatível.

## 14. Fluxos do Telegram

Quero suportar solicitações como:

- god psp
- Baixa esse jogo só no Deck.
- Instala no RG505 e no celular.
- Deixa esse jogo disponível no catálogo.
- Quero jogar por streaming no celular.
- Instala no PC para jogar remotamente.
- Não baixa no celular.
- Transfere para o RG505.
- Libera o espaço desse jogo no celular.
- Quero continuar meu último jogo.
- Quais jogos posso jogar por streaming?
- Quais jogos tenho instalados no celular?
- Quais jogos funcionam offline?

Utilize botões interativos quando apropriado.

Preserve os mecanismos existentes de segurança contra callbacks antigos, toque duplo e solicitações duplicadas.

## 15. Instalação sob demanda

No POCO X7 Pro, nenhum arquivo de jogo deverá ser baixado simplesmente porque ele apareceu na biblioteca universal.

O fluxo padrão será:

1. Abro o aplicativo.
2. Visualizo a biblioteca.
3. Seleciono um jogo.
4. Escolho baixar localmente ou jogar por streaming.
5. Se escolher baixar, o sistema verifica espaço e compatibilidade.
6. O conteúdo autorizado é transferido ou adquirido.
7. O jogo é verificado.
8. A tradução compatível é preparada.
9. O emulador é configurado.
10. O save compatível é restaurado ou sincronizado com segurança.
11. O jogo fica disponível localmente.

Caso o jogo já esteja disponível em um dispositivo autorizado ou no servidor, avalie a reutilização da instalação ou dos arquivos compatíveis.

Evite downloads repetidos quando uma transferência local segura for mais adequada.

O usuário deverá poder cancelar a operação.

Downloads interrompidos deverão ser retomáveis.

## 16. Gerenciamento de armazenamento

O celular deverá possuir uma política de armazenamento própria.

Implemente:

- Espaço disponível.
- Espaço utilizado por jogos.
- Espaço utilizado por emuladores.
- Espaço utilizado por saves.
- Espaço utilizado por traduções.
- Espaço utilizado por cache.
- Downloads incompletos.
- Arquivos temporários.
- Reserva mínima de armazenamento.
- Reserva para tarefas simultâneas.
- Estimativa de extração.
- Estimativa de instalação.

Permita configurar um limite de armazenamento destinado ao Commander.

Não utilize todo o espaço livre do smartphone.

Preserve espaço para fotos, aplicativos, atualizações do sistema e uso cotidiano.

Antes de baixar, verifique a necessidade total de armazenamento, não apenas o tamanho compactado.

## 17. Liberar espaço sem perder progresso

Implemente uma ação denominada Liberar espaço ou equivalente.

Ao utilizar essa ação, o sistema deverá:

1. Identificar os arquivos locais gerenciados daquele jogo.
2. Verificar se existem saves válidos.
3. Criar backup quando necessário.
4. Verificar integridade.
5. Sincronizar progresso quando disponível.
6. Preservar o passaporte do jogo.
7. Preservar histórico.
8. Preservar traduções e patches disponíveis em outros locais.
9. Preservar configurações.
10. Remover ou arquivar somente a instalação selecionada.

A ação não deverá remover o jogo do catálogo.

Não deverá apagar a instalação de outros dispositivos.

Não deverá apagar os saves originais.

Não deverá propagar exclusões automaticamente.

Respeite a política de quarentena e recuperação existente.

Uma futura reinstalação deverá restaurar o ambiente compatível com o progresso anterior.

## 18. Proteção contra sincronização incorreta

Implemente regras explícitas para distinguir:

- Remoção local.
- Arquivamento.
- Remoção do catálogo.
- Exclusão permanente.
- Desinstalação.
- Substituição de versão.
- Migração de dispositivo.
- Transferência.
- Sincronização.

A exclusão de um arquivo em um dispositivo não deverá resultar automaticamente na exclusão em todos os demais.

Não utilize sincronização bidirecional genérica com propagação irrestrita de exclusões.

Utilize manifestos, identificadores estáveis, hashes, estados de instalação e políticas específicas por categoria de dados.

Preserve os arquivos não gerenciados pelo Commander.

Em caso de inconsistência:

- Preserve os dados.
- Registre o conflito.
- Evite alterações destrutivas.
- Permita recuperação.

Implemente testes específicos para exclusões acidentais, sincronização incompleta e perda de conectividade.

## 19. Continuidade de gameplay

Quero começar um jogo no Steam Deck, continuar no celular e depois continuar no RG505, sempre que houver compatibilidade.

Implemente sincronização segura de:

- Saves normais.
- Cartões de memória.
- Save states compatíveis.
- Progresso.
- Histórico.
- Conquistas, quando permitido.
- Configurações portáveis.

Diferencie save normal de save state.

Não presuma que save states de diferentes emuladores, versões, sistemas ou arquiteturas são compatíveis.

Priorize saves normais como mecanismo universal de continuidade quando apropriado.

Utilize:

- Hashes.
- Manifestos.
- Estado comum anterior.
- Escrita atômica.
- Controle de concorrência.
- Backup.
- Histórico.
- Time Machine.
- Detecção de conflitos.

Não utilize apenas o horário para decidir qual save deverá prevalecer.

Não restaure progresso antigo automaticamente sobre progresso mais recente.

## 20. Saves durante streaming

Durante streaming, o jogo é executado no anfitrião.

O save gerado deverá ser tratado como pertencente à instalação executada no anfitrião, não como um save local do dispositivo cliente.

Ao finalizar uma sessão:

- Detecte o encerramento quando possível.
- Verifique se o save está consistente.
- Crie backup.
- Sincronize conforme política.
- Atualize o progresso do catálogo.

Não confunda transmissão de imagem com transferência de arquivos de progresso.

Caso posteriormente eu escolha executar o jogo localmente no celular, utilize o save do anfitrião somente após validar sua compatibilidade.

Não permita que duas sessões simultâneas sobrescrevam o mesmo progresso silenciosamente.

## 21. Commander Android Agent

Desenvolva uma arquitetura compartilhada para Android.

O mesmo núcleo deverá atender:

- RG505.
- POCO X7 Pro.
- Tablets Android.
- Outros portáteis Android.

Utilize perfis específicos para diferenças de:

- Sistema operacional.
- Hardware.
- GPU.
- Armazenamento.
- Permissões.
- Controles.
- Tela.
- Desempenho.
- Bateria.
- Emuladores.
- Frontend.

Avalie se o aplicativo Commander Mobile também pode funcionar como interface do RG505.

Preserve a integração existente com Daijishō durante a evolução.

Não substitua imediatamente uma solução funcional por outra não validada.

## 22. Emulação no POCO X7 Pro

Inventarie o aparelho real.

Considere:

- Dimensity 8400-Ultra.
- GPU Mali-G720.
- Versão efetiva do Android.
- HyperOS.
- RAM.
- Armazenamento.
- Vulkan.
- OpenGL.
- Bluetooth.
- USB.
- Restrições de bateria.
- Restrições de armazenamento.

Pesquise e valide os emuladores atuais adequados ao hardware.

Considere todas as plataformas tecnicamente viáveis.

Avalie:

- RetroArch.
- PPSSPP.
- DuckStation.
- Emuladores de PS2 compatíveis.
- Dolphin.
- melonDS.
- Azahar.
- Flycast.
- Vita3K.
- Emuladores de Switch compatíveis.
- Soluções de execução de jogos de PC compatíveis com Android e Mali.
- Demais alternativas relevantes.

Os nomes acima são candidatos, não uma ordem obrigatória de instalação.

Verifique procedência, manutenção, versão e compatibilidade.

Não instale APKs de origem duvidosa.

Não realize root ou desbloqueio de bootloader como requisito padrão.

## 23. Configurações por dispositivo

Não sincronize indiscriminadamente arquivos de configuração entre Steam Deck, RG505 e celular.

Uma configuração excelente para o Steam Deck pode ser inadequada para o RG505.

Uma configuração do PCSX2 pode não ser diretamente compatível com um emulador Android.

Separe:

- Preferências globais.
- Configurações por usuário.
- Configurações por jogo.
- Configurações por emulador.
- Configurações por versão.
- Configurações por dispositivo.
- Configurações de streaming.

Compartilhe conhecimento, não necessariamente os mesmos arquivos de configuração.

Utilize o Game Passport para registrar perfis e evidências.

## 24. Smart Performance Mobile

Implemente perfis específicos para o smartphone.

Minha prioridade é qualidade gráfica máxima que preserve uma experiência fluida.

Depois, economia de bateria.

No celular, também existe a necessidade de preservar bateria para uso cotidiano.

Considere:

- FPS.
- Frametime.
- Temperatura.
- Consumo.
- Thermal throttling.
- Resolução.
- Renderer.
- Limitações da GPU Mali.
- Condições de carga.
- Duração da sessão.
- Emulação local versus streaming.

Não contorne proteções térmicas.

Não prometa controle de hardware que o Android não disponibiliza.

Utilize apenas mecanismos compatíveis com as permissões existentes.

## 25. Controles

Implemente:

- Controles touch.
- Bluetooth.
- USB.
- Controles telescópicos.
- Controle de PS5.
- GameSir.
- Perfis por plataforma.
- Perfis por emulador.
- Perfis por jogo.
- Navegação do aplicativo por controle.
- Detecção de conexão e desconexão.

Adapte a experiência conforme o dispositivo.

No RG505, considere seus controles físicos integrados.

No celular, considere toque e controles externos.

Não sobrescreva configurações manuais existentes sem proteção.

## 26. Recursos equivalentes ao Deck

Quero que o aplicativo Android incorpore, conforme viabilidade técnica, todas as funcionalidades existentes e planejadas do Deck Commander.

Inclua:

- Pesquisa.
- Descoberta.
- Biblioteca universal.
- Game Passport.
- Traduções.
- OCR.
- Detonados.
- Cheats.
- Turbo.
- Rewind.
- Save states.
- Histórico de dez estados.
- Quick Resume.
- Fast Exit.
- RetroAchievements.
- Time Machine.
- Commander Doctor.
- Smart Storage.
- Update Guardian.
- Smart Performance.
- Música.
- Spotify.
- Streaming.
- Modo viagem.
- Modo Família.
- Backlog.
- Coleções.
- Favoritos.
- Recomendações.
- Diário gamer.
- Radar de ports.
- Radar de emuladores.
- Radar de traduções.

Não tente simplesmente executar o Decky no Android.

Crie interfaces equivalentes apropriadas ao sistema operacional.

Mantenha uma matriz de compatibilidade por dispositivo e recurso.

Quando uma funcionalidade não for tecnicamente viável em determinado emulador ou sistema, documente a limitação e implemente alternativas legítimas quando existirem.

## 27. Funcionamento offline

O aplicativo deverá manter uma cópia local dos metadados necessários.

Sem conexão com o servidor, quero continuar conseguindo:

- Visualizar a biblioteca em cache.
- Identificar jogos instalados.
- Abrir jogos locais.
- Consultar capas armazenadas.
- Consultar detonados offline.
- Utilizar saves locais.
- Utilizar configurações locais.
- Registrar progresso.

Quando a conexão retornar, sincronize as alterações pendentes.

Não impeça a abertura de um jogo local porque o servidor está indisponível.

Streaming deverá ser apresentado como indisponível quando não existir conexão adequada com o anfitrião.

## 28. Android em background

Implemente execução em background utilizando mecanismos oficiais do Android.

Avalie WorkManager, serviços em foreground quando aplicáveis e outras APIs adequadas.

Considere as restrições do HyperOS.

Implemente:

- Downloads retomáveis.
- Transferências.
- Sincronização.
- Atualização de catálogo.
- Notificações.
- Backups.
- Tarefas agendadas.
- Recuperação após reinicialização.

Respeite as limitações do sistema operacional.

Não prometa execução contínua quando o Android puder suspender o processo.

Não exija que o usuário mantenha o aplicativo permanentemente aberto.

Evite consumo excessivo de bateria.

## 29. Preferências de rede

Permita configurar:

- Downloads somente no Wi-Fi.
- Sincronização pesada somente no Wi-Fi.
- Streaming por Wi-Fi.
- Streaming por dados móveis, mediante escolha.
- Limite de consumo.
- Limite de velocidade.
- Downloads durante carregamento.
- Pausa com bateria baixa.
- Pausa durante gameplay.
- Retomada automática.

Não realize downloads grandes inesperadamente utilizando dados móveis.

## 30. Segurança do aplicativo

O smartphone é um dispositivo pessoal.

Atue exclusivamente sobre dados e funcionalidades relacionadas ao Deck Commander.

Não acesse:

- Mensagens.
- Contatos.
- Aplicativos bancários.
- Credenciais pessoais.
- Fotos pessoais não relacionadas ao projeto.
- Autenticação.
- Arquivos não necessários.
- Dados privados de outros aplicativos.

Utilize permissões mínimas.

Avalie Storage Access Framework, diretórios específicos do aplicativo e mecanismos oficiais de compartilhamento.

Respeite as restrições de acesso aos diretórios privados dos emuladores.

Se determinado emulador não disponibilizar uma forma autorizada de sincronizar saves, documente a limitação e investigue exportação ou importação suportada.

Não contorne a segurança do Android.

Não mantenha ADB exposto publicamente.

Implemente:

- Pareamento seguro.
- Identidade do dispositivo.
- Autenticação.
- Armazenamento seguro de credenciais.
- Revogação.
- TLS quando aplicável.
- Validação de comandos.
- Atualização segura.
- Verificação de integridade.
- Desinstalação segura.

## 31. Aquisição e transferência autorizadas

Todas as operações envolvendo jogos, patches, traduções e arquivos deverão respeitar as permissões de uso e distribuição aplicáveis.

Utilize:

- Biblioteca pessoal autorizada.
- Backups autorizados.
- Homebrews.
- Conteúdo de domínio público.
- Conteúdo de livre distribuição.
- Fontes legítimas configuradas.

Não considere a disponibilidade de um arquivo na internet como prova de autorização.

Não utilize mecanismos para contornar DRM ou proteções de acesso.

Separe a pesquisa de metadados da aquisição de arquivos.

## 32. HomeLab como central de disponibilidade

Avalie a utilização do servidor Debian como núcleo permanente de:

- Catálogo.
- Telegram.
- API do Commander.
- Filas.
- Dispositivos.
- Backups.
- Saves.
- Patches.
- Traduções.
- Biblioteca autorizada.
- Manifestos.
- Monitoramento.
- Histórico.
- Autenticação.

Quero que o celular consiga consultar o catálogo mesmo quando Steam Deck e RG505 estiverem desligados, desde que o servidor esteja disponível.

Não torne o servidor obrigatório para executar jogos locais.

Crie cache local e mecanismos de recuperação.

## 33. API compartilhada

O Telegram, Decky e aplicativo Android deverão utilizar contratos compartilhados.

Evite implementar regras de negócio diferentes para cada interface.

Defina APIs versionadas para:

- Catálogo.
- Busca.
- Jogos.
- Edições.
- Instalações.
- Dispositivos.
- Capacidades.
- Filas.
- Downloads.
- Streaming.
- Saves.
- Traduções.
- Atualizações.
- Diagnóstico.
- Armazenamento.
- Preferências.
- Eventos.
- Notificações.

Implemente autenticação, autorização por operação, idempotência e controle de concorrência.

Não permita que um dispositivo execute comandos administrativos indiscriminados em outro.

## 34. Testes obrigatórios

Crie cenários específicos para provar que a arquitetura não causa problemas de sincronização.

Teste:

1. Um jogo instalado apenas no Deck aparece no catálogo do celular sem ser copiado.
2. A instalação no celular não instala automaticamente no RG505.
3. Uma seleção múltipla instala somente nos destinos escolhidos.
4. A exclusão local não apaga o jogo em outros dispositivos.
5. Liberar espaço não apaga saves.
6. Uma reinstalação recupera o progresso compatível.
7. Streaming não baixa os arquivos do jogo no cliente.
8. O encerramento do streaming atualiza corretamente o progresso quando disponível.
9. Dois saves conflitantes são preservados.
10. Uma configuração gráfica do Deck não é aplicada incorretamente ao RG505.
11. Um save state incompatível não é carregado.
12. O dispositivo offline mantém tarefas pendentes.
13. O celular funciona offline com jogos locais.
14. O download interrompido é retomado.
15. Falta de espaço impede instalação insegura.
16. Falha de autenticação não compromete os demais dispositivos.
17. Um anfitrião indisponível não trava a interface.
18. Wake-on-LAN funciona nos ambientes compatíveis.
19. O streaming funciona na rede local e, quando disponível, remotamente.
20. O aplicativo mantém suas configurações após reinicialização.
21. Atualizações não sobrescrevem dados importantes.
22. O Telegram permanece responsivo durante operações pesadas.
23. A remoção de um dispositivo revoga seus acessos.
24. Os serviços normais do smartphone permanecem intactos.

Utilize ambientes isolados e conteúdo autorizado.

Não execute testes destrutivos em saves reais.

Diferencie testes automatizados, laboratório, integração e validação física.

## 35. Critérios de aceite do aplicativo

O Commander Mobile somente poderá ser considerado funcional quando for possível:

- Abrir o aplicativo no celular.
- Visualizar a biblioteca universal.
- Pesquisar um jogo.
- Consultar suas informações.
- Identificar suas modalidades de execução.
- Escolher instalação local.
- Baixar conteúdo autorizado sob demanda.
- Executar o jogo pelo emulador correspondente.
- Escolher streaming.
- Conectar ao anfitrião configurado.
- Jogar sem baixar o arquivo local.
- Sincronizar progresso compatível.
- Liberar espaço sem perder o save.
- Continuar utilizando o celular normalmente.

Não considere uma interface estática como aplicativo funcional.

Não utilize dados simulados como evidência de integração real.

## 36. Ordem de desenvolvimento

Organize a expansão nas seguintes etapas:

### Fase 1 — Base compartilhada

- Inventário.
- Commander Android Agent.
- Perfis de dispositivos.
- Catálogo universal.
- API.
- Separação entre catálogo e instalações.
- Política de sincronização.
- Seleção de destinos pelo Telegram.

### Fase 2 — Commander Mobile

- Aplicativo Android.
- Pareamento.
- Autenticação.
- Biblioteca.
- Pesquisa.
- Detalhes dos jogos.
- Instalação sob demanda.
- Integração com emuladores.
- Controles.

### Fase 3 — Commander Stream

- Anfitriões.
- Sunshine.
- Moonlight.
- Wake-on-LAN.
- Perfis de streaming.
- Inicialização direta dos jogos.
- Streaming local.
- Streaming remoto.
- Gerenciamento de sessões.

### Fase 4 — Continuidade

- Saves.
- Game Passport.
- Traduções.
- Histórico.
- Time Machine.
- Liberar espaço.
- Recuperação.
- Funcionamento offline.

### Fase 5 — Experiência avançada

- Smart Performance Mobile.
- Commander Doctor.
- Modo viagem.
- Recomendações.
- Conquistas.
- Detonados.
- Cheats.
- Música.
- Demais funcionalidades tecnicamente viáveis.

### Fase 6 — Validação

- Testes.
- Auditoria.
- Segurança.
- Regressão.
- Benchmarks.
- Validação no POCO X7 Pro.
- Validação no RG505.
- Validação no Steam Deck.
- Integração com PC e HomeLab.

Reorganize atividades quando necessário para respeitar dependências técnicas.

Não abandone os requisitos anteriormente estabelecidos.

## 37. Autonomia

Esta expansão está aprovada para desenvolvimento.

Você está autorizado a investigar, implementar, testar, corrigir e integrar as funcionalidades dentro do escopo do projeto e das permissões disponíveis.

Não solicite autorização para cada decisão técnica rotineira.

Não encerre após produzir um planejamento.

Não interrompa todas as atividades quando um dispositivo estiver indisponível.

Agrupe as intervenções humanas indispensáveis.

Caso seja necessário conectar meu celular inicialmente por USB, autorizar o ADB, instalar um aplicativo ou conceder permissões oficiais, prepare um procedimento único e objetivo.

Não contorne mecanismos de segurança ou aprovações obrigatórias.

Não realize root, desbloqueio de bootloader, alterações de ROM ou operações irreversíveis sem autorização específica.

Atualize permanentemente os documentos de continuidade.

## 38. Objetivo final

Quero que todos os meus dispositivos façam parte de um único ecossistema.

Quero abrir o aplicativo do celular e visualizar todos os meus jogos.

Quero selecionar qualquer jogo e decidir:

- Jogar localmente.
- Baixar para jogar.
- Jogar por streaming.
- Instalar em outro dispositivo.
- Manter apenas no catálogo.
- Liberar armazenamento.

Quero realizar essas mesmas ações pelo Telegram e, quando aplicável, pelo Decky.

Quero compartilhar meu progresso, minhas traduções, meu histórico e o conhecimento adquirido pelo sistema.

Não quero duplicar arquivos desnecessariamente.

Não quero sincronizações perigosas.

Não quero lotar o armazenamento do celular.

Não quero depender de um aparelho específico para gerenciar toda a biblioteca.

Quero uma experiência integrada semelhante à de uma plataforma moderna de jogos, utilizando emulação, execução nativa e streaming de forma transparente.

Incorpore esta expansão ao Documento Mestre, reconcilie os requisitos existentes, organize a implementação e continue autonomamente.

Não aguarde nova aprovação para começar.
</pasted_content id="1796">
