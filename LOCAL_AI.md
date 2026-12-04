# Deck Commander — adaptador de IA local

Este adaptador usa o mesmo catálogo e estado da Empresa Virtual que Codex e
Claude Code: `config/empresa/perfis.json` e `dc.empresa_virtual`. Um modelo
local é opcional; falha ou ausência dele não interrompe o orquestrador
determinístico. Não reative a fila de produto sem autorização explícita do
proprietário e não escreva coordenadamente sem lease de Engenheiro-Chefe.
