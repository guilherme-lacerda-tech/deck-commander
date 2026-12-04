# Recuperação de contexto — 02/12/2026

## Fontes recuperadas

- Repositório: `C:/dev/dc-consolida`, branch `consolida/2026-11-28`, HEAD
  `df5745f` no início da retomada.
- Claude Code: sessões locais `db9f0783-1543-444c-b486-b757eebc1aaa` e
  `0ab883c2-cb06-4a9a-abad-296cf0245f59`; período efetivamente lido:
  30/11–01/12/2026.
- Documentação reconciliada: `FILA_EXECUCAO_LOCAL.md`,
  `HANDOFF_IA_LOCAL.md`, `docs/execution/EXECUTION_STATE.json`,
  `docs/native-engine/{NOITE,PILOTO_GOW,STATUS}.md` e o código de instalação
  e métricas.

## Solicitações humanas recuperadas

1. Finalizar SoH Commander, GoW nativo, atalhos e métricas sem sobrescrever
   instalações oficiais ou repetir builds.
2. Usar Windows, WSL e SSH para operações necessárias e documentar o estado.
3. Confirmar os atalhos na Biblioteca Steam e corrigir a navegação por setas
   no Commander Play.

## Evidências independentes desta retomada

- SoH remoto: manifesto com 20.370 entradas válido antes da integração de
  telemetria; ROM vinculada e lançador executável.
- GoW: runner existente validado por manifesto/`ldd`; ISO do Deck disponível;
  extração de preparação terminou com a revisão dublada sinalizada como
  experimental. O atalho foi processado pelo mecanismo de plugin.
- Métricas: `tests/test_native_metricas.py` passou (3 testes); conjunto
  focado de Play e métricas passou (45 testes).

## Lacunas declaradas

- Não há sessão Claude local posterior a 01/12/2026 nas fontes identificadas.
- Não foi feita importação de histórico do Codex: as sessões locais existentes
  não foram indexadas nesta retomada para evitar ampliar a leitura a conversas
  não relacionadas.
- A execução física dos atalhos, desempenho, áudio, controles e saves no
  Steam Deck exige a observação do proprietário. Nenhuma delas é inferida de
  build, hash ou criação de atalho.

## Próxima ação recuperável

No Deck, abrir `Commander Play`, testar o D-pad, e abrir os atalhos
`Zelda OoT — port nativo (build Commander)` e
`God of War — port nativo (experimental)`. Os logs e resumos novos ficam em
`~/native-logs/soh/` e `~/native-logs/gow/`; preservar os existentes.
