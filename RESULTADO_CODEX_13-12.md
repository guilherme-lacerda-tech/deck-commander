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
