# Evidências — implantação da Empresa Virtual

## E0 — preservação

- Checkpoint: `work/empresa-checkpoints/E0-20261203T115725`.
- O patch rastreado foi aplicado com `git apply --check` em worktree isolado.
- A fila de produto segue em `SUSPENSO_REQUER_AUTORIZACAO_EXPLICITA`.

## E1/E2/E3 — núcleo e interoperabilidade

- Catálogo canônico: `config/empresa/perfis.json`; 122 IDs únicos, hash de
  catálogo `d66faeb0d1d17a3993c171ab7b66287895690dc9a8c659da1a510454b2e93041`.
- Testes de laboratório: `py -3.12 -m pytest tests/test_empresa_virtual.py -q`:
  6 aprovados em 9,05 s (03/12/2026).
- Fixture persistente de transferência: liderança local → Claude, com tarefa,
  artefato e auditoria preservados em `work/empresa-interoperabilidade-fixture`.
- Fixture de capacidade: 122/122 probes sequenciais concluídos em
  `work/empresa-profiles-fixture`; 122 `VALIDADO_LAB`, 0 `VALIDADO_ALVO`.
- Inferência local: `ollama run qwen2.5-coder:7b` retornou
  `LOCAL_RUNNER_OK` em 17,1 s. Isso prova disponibilidade de inferência local,
  não substitui o teste EMP-006 completo de patch/teste nem certifica o modelo.
- EMP-006: em fixture descartável, `qwen2.5-coder:7b` propôs o diff que troca
  `a - b` por `a + b`. O modelo inseriu cercas Markdown apesar da instrução;
  o diff interno foi revisado, aplicado isoladamente e testado. A evidência é
  de laboratório e a limitação de formatação ficou registrada.
- Roteamento por domínio e gate independente foram acrescentados ao núcleo;
  testes EMP-008/EMP-009 verificam PS2/GBA/PS3/Telegram, fallback de pesquisa
  e recusam autocertificação do produtor.
- O núcleo também serializa recurso exclusivo e bloqueia a terceira repetição
  da mesma assinatura de falha, encaminhando a tarefa para nova hipótese.
- EMP-010/019/027: fixtures cobrem reprovação controlada, correção certificada,
  retry com limite, publicação de staging verificando hash e rollback rastreável.

## Limites conhecidos

- Claude Code não foi executado como binário nesta máquina: adaptação é
  projetada e o handoff foi testado contra o formato persistente, não contra a
  sessão Claude real.
- Nenhum perfil está validado no Steam Deck nem autorizado a reativar produto.

## Auditoria local consolidada

- Regressão em 03/12/2026: 17/17 testes do núcleo e 5/5 testes dos pilotos
  passaram em Windows LAB.
- Snapshot de integridade calculado para catálogo, núcleo, testes e as três
  fixtures. Alterações posteriores exigem nova verificação de hash e regressão.
- Nenhum teste desta auditoria abriu, alterou ou executou o produto, Steam,
  jogos instalados, saves ou o Steam Deck.
