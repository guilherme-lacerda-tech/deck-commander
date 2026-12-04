# Plano mestre de execução — 02/12/2026

Fonte de prioridade: `docs/governance/DIRETRIZES_PERMANENTES.md`. Este plano
substitui a meta anterior de entregar o runtime experimental do God of War como
resultado final; os artefatos anteriores permanecem preservados e classificados.

## Fase 0 — segurança e continuidade

- [x] Ler a diretriz integral, registrar sua proveniência e preservar o checkout.
- [x] Implementar estado local atômico para retomada oficial do Codex, com
  parada manual e bloqueio em estados ambíguos.
- [x] Criar a tarefa local `Deck Commander - Retomada Codex` a cada 15 minutos.
  Ela inicia desativada e só enfileira uma mensagem para uma sessão CLI
  explicitamente vinculada; não inicia chat da aplicação nem burla limites.
- [ ] Validar o primeiro ciclo real somente após a vinculação explícita de uma
  sessão CLI e disponibilidade de cota. A simulação/testes são evidência de
  segurança, não evidência de retomada remota.

## Fase 1 — orquestração local mensurável

- [x] Manter fila Native com dependências, lease, heartbeat, retry e pausa.
- [x] Registrar métricas por tarefa (modelo/executor, duração, sucesso, testes,
  escalonamento e motivo) em `dc.native.orquestracao`.
- [x] Integrar critérios de aceite, orçamento e recurso preferido aos pedidos da
  fila e expor o resumo na CLI.
- [ ] Executar lote local de baixa prioridade e registrar throughput real do
  Acer, sem competir com uso interativo.

## Fase 2 — baseline e diagnóstico do piloto GoW 1

- [x] Inventariar e validar o executável compatível, sem distribuir conteúdo de
  jogo. O gate de `.text` aceita o SCUS-97399 dublado para o candidato v0.6.1.
- [ ] Manter o runtime anterior como `experimental/rejeitado para entrega`: há
  relato de cerca de 10 FPS, artefatos e estética inadequada. Não reutilizá-lo
  como certificação.
- [ ] Avaliar o candidato comunitário de recompilação estática em ambiente
  isolado SteamOS/Distrobox. A compatibilidade de código foi comprovada e o
  build WSL está bloqueado apenas por Qt6 ausente; faltam build Deck e medidas.
  O candidato não é um remaster completo e não deve ser implantado como tal.
- [ ] Corrigir e validar Commander Play no hardware para D-pad, A/B/X/Y,
  L1/R1 entre abas e gatilhos sem emulação de mouse indevida.

## Fase 3 — POC Commander Remaster de cena real

- [x] Implementar gate de POC que rejeita staging/upscale: exige integração ao
  runtime, recurso com proveniência, quatro comparações e medição física.
- [ ] Selecionar uma cena jogável representativa e captar referências legais.
- [ ] Construir uma POC integrada ao runtime nativo com materiais, iluminação,
  geometria/efeitos ou interface realmente modernizados — não uma cena-cubo,
  vídeo externo ou escala de resolução.
- [ ] Conservar baseline fiel e tornar melhorias opcionais/versionadas.
- [ ] Medir 720p interno no mínimo, preferencialmente 1280x800, frame pacing,
  controles, áudio, save e estabilidade no Steam Deck físico.

## Gates de publicação

`Experimental` é permitido apenas para investigação. `Native Edition` exige
execução nativa, controles e evidência física. `Enhanced` exige melhorias
verificadas além de desempenho. `Remastered` exige POC integrada aprovada,
comparações visuais, desempenho sustentável e regressão de gameplay ausente.
Nenhum estado inferior recebe nome comercial de edição final.
