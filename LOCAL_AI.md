# Deck Commander — adaptador de IA local

> **Diretriz permanente de uso pessoal (13/12/2026, ordem do proprietário):** o Deck Commander é de uso
> pessoal. Priorize funcionar, simplicidade e autonomia; sem cadastros redundantes, confirmações repetidas,
> preenchimento manual do que a fonte fornece, dependência obrigatória de catálogo específico ou bloqueio por
> dado desatualizado. Mantenha só integridade, proteção de dados, credenciais, isolamento dos aparelhos,
> procedência autorizada e rollback; risco não crítico = avisar e seguir. Texto completo:
> `docs/DIRETRIZ_USO_PESSOAL.md`. Vale para Claude, Codex, IAs locais e Empresa Virtual.

Este adaptador usa o mesmo catálogo e estado da Empresa Virtual que Codex e
Claude Code: `config/empresa/perfis.json` e `dc.empresa_virtual`. Um modelo
local é opcional; falha ou ausência dele não interrompe o orquestrador
determinístico. Não reative a fila de produto sem autorização explícita do
proprietário e não escreva coordenadamente sem lease de Engenheiro-Chefe.
