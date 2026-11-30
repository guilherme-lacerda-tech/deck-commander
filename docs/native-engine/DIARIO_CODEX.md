# Diário Codex — Native Engine

## 30/11/2026

- Li integralmente a diretriz do dono, o inventário e a seção Native Engine da fila.
- Criei o pacote isolado `dc/native/`: estados §9, cadastro inicial, fila JSON atômica com lease/heartbeat/retry/pausa/retomada/cancelamento, evidências, gate e comparação.
- Cadastrei SoH, GoW comunidade, GoW automático e DMC1/DMC3 automático como `EM_ENGENHARIA`.
- Documentei arquitetura, decisões de licença verificadas na fonte e proposta visual do Commander Play sem modificar o Play.
- Não baixei jogo, ISO, ROM, BIOS ou firmware; não executei binários externos, não implantei no Deck e não alterei arquivos existentes.

## 30/11/2026 — etapa 2

- Atualizei `codex/native-engine-30-11` com `origin/main` e li os relatórios reais `PILOTO_SOH.md` e `PILOTO_GOW.md` publicados pelo Claude.
- Registrei de modo idempotente no Native Engine: build do SoH em 11 min 43 s e sua comparação estática com a AppImage; build comunitário do GoW em 32 min/0 erros, `SCUS_973.99`, SHA-1, cópia de trabalho do ISO dublado alinhada e bloqueio de captura VU1/IRX.
- Mantive todos os projetos em `EM_ENGENHARIA`; a medição física no Deck, áudio dublado, saves, controles e comparação dinâmica continuam pendentes. Nenhum foi certificado.
- Integrei uma consulta somente-leitura ao Commander Play e o bloco recolhido “Port nativo”, sem caminho de jogar ou instalar versões não certificadas.
- Adicionei `python -m dc.native relatorio`, que gera `docs/native-engine/STATUS.md` a partir do catálogo e das evidências persistentes.

## 30/11/2026 — etapas 3 a 8

- Generalizei instalação lateral verificada por `MANIFESTO`, com rollback restrito à pasta `*-commander`, pedido de atalho pelo plugin e integração de backup de saves ao Time Machine.
- Adicionei perfil de laboratório opt-in, desligado por padrão, que recusa trabalho quando GPU não é mensurável/está ocupada ou quando RAM, disco ou temperatura não deixam margem.
- Adicionei worker de fila para comandos determinísticos documentados, com lease/heartbeat/evidência e sem executar jogos.
- Registrei as pesquisas PS3, PS4 e o fluxo de tradução/dublagem. Nenhum jogo, firmware, ISO, BIOS ou binário externo foi baixado ou executado nesta etapa.

## 30/11/2026 — revisão e Commander Remaster

- Corrigi duas falhas de robustez encontradas na revisão: uma tarefa idempotente agora aceita o comando fornecido depois da solicitação inicial, e o rollback de instalação limpa o registro mesmo se a pasta já tiver sido removida manualmente. Ambas têm regressão automatizada.
- Integrei ao `dc/native` as edições Original, Native, Enhanced, Remastered e Ultimate, mantendo a revisão de origem separada e a baseline Native em registro próprio. Edições acima de Native só chegam a `CERTIFICADO` depois de a baseline Native também estar certificada.
- A fila agora aceita dependências no mesmo grafo e o Remaster ganhou cache atômico por conteúdo, ferramenta, versão e perfil. Não foi executada transformação de recurso nem criada uma alegação de remaster pronto.
- Acrescentei `/native` ao Telegram como leitura de `STATUS.md`: resume estados e bloqueios sem gerar relatório, enfileirar, instalar ou executar port. Atualizei a matriz com NE-* e RM-* e seus estados reais.

## 30/11/2026 — áudio e cinemáticas Enhanced do God of War

- Sincronizei `origin/main` antes desta leva e li o catálogo/processor de recursos publicado pelo Claude. Implementei decodificação Python VAGp/VPK PS-ADPCM para WAV com cabeçalhos validados e testes inteiramente sintéticos; as fontes técnicas estão registradas em `AUDIO_GOW.md`.
- Li o cache real de cinemáticas em `D:\DeckCommander\native\remaster\gow1\saida-tv\cache.json`: havia três entradas no snapshot. Elas viraram evidência idempotente e tarefa `Remaster: cinemáticas HD em staging` da edição Enhanced, explicitamente ainda não integrada ao runtime.
- Li somente o código do port comunitário no WSL e documentei, sem alteração ou compilação, os pontos de carga de filme, serviço MPEG/IPU, anel de vídeo e riscos de áudio/legenda em `GOW_VIDEO_EXTERNO.md`.
- Atualizei o bloco Port nativo para expor cada edição disponível e somente o que ela comprova; não há botão de jogar.

## 30/11/2026 — avisos, experimental e piloto DMC3

- Sincronizei `origin/main` antes de iniciar a leva. Criei avisos idempotentes do Native Engine no canal de notificações já usado pelo Telegram: a primeira observação só cria a base; depois, estado e SHA-256 de evidência só são enviados uma vez.
- O Play agora só oferece “Instalar experimental no Deck” a uma edição `EXPERIMENTAL` que já tenha pacote preparado, após confirmação explícita. O fluxo usa a instalação lateral verificada e registra evidência; não cria nem promove botão padrão de jogar.
- Pesquisei documentação e listas públicas de ps2-native-recomp, PS2Recomp, PCSX2 e projetos comunitários, sem baixar mídia nem binário. Registrei em `PILOTO_DMC.md` que `SLES_541.86` não tem suporte nativo comprovado, suas hipóteses de regressão e o plano condicionado a disco autorizado.

## 30/11/2026 — compatibilidade do executável dublado do GoW

- Após sincronizar novamente com `origin/main`, registrei como bloqueio no Native Engine que o `SCUS_973.99` do disco dublado tem SHA-256 `902c543e…`, diferente do `ec9397d2…` aceito pelo port comunitário. A dublagem modificou o executável; o teste do Claude para verificar se ainda recompila está em andamento. Não tratei a compilação prévia como compatibilidade desse hash, não instalei e não certifiquei nada.
