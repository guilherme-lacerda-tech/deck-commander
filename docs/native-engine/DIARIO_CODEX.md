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
