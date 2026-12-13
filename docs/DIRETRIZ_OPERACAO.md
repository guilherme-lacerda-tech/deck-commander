# DECK COMMANDER — DIRETRIZ DE OPERAÇÃO (vigente desde 11/12/2026 16h)

> **Diretriz permanente de uso pessoal (13/12/2026, ordem do proprietário):** o Deck Commander é de uso
> pessoal. Priorize funcionar, simplicidade e autonomia; sem cadastros redundantes, confirmações repetidas,
> preenchimento manual do que a fonte fornece, dependência obrigatória de catálogo específico ou bloqueio por
> dado desatualizado. Mantenha só integridade, proteção de dados, credenciais, isolamento dos aparelhos,
> procedência autorizada e rollback; risco não crítico = avisar e seguir. Texto completo:
> `docs/DIRETRIZ_USO_PESSOAL.md`. Vale para Claude, Codex, IAs locais e Empresa Virtual.

Substitui `dc-operacao-nativa/DIRETRIZ_OPERACAO_LOCAL_AUTONOMA.md` (10/12, preservada como histórico).
Decisões do dono em 11/12/2026: prioridade PS4 → PS3 → PS2; **só port, nada de emulação**, mesmo com qualidade
gráfica reduzida para rodar no Steam Deck; usar **todas as IAs gratuitas da internet** além das locais.

## Trabalhadores

- Garlic/PS4 (ps4-27b), Ollama/notebook (qwen3-coder:30b) e nuvem gratuita (Gemini cota grátis; OpenRouter só
  modelos `:free`, conta sem crédito). Nenhum backend Claude/Codex nem serviço pago. Orçamento: R$ 0.
- Para a nuvem só saem especificações, testes e código do nosso repositório e de projetos abertos. Nunca arquivos de
  jogo, saves, dados pessoais, caminhos pessoais ou credenciais.

## Regras que continuam valendo

- Nenhum comando ou patch gerado por modelo roda às cegas: candidato → oráculo congelado no sandbox WSL/bwrap →
  publicação só se aprovado. Candidatos não alteram oráculos.
- Preservar jogos, saves, configurações pessoais, GL Games, histórico Git, SSH estrito e isolamento.
  Não burlar DRM, criptografia ou controles de acesso.
- Resultado de FPS exige execução física no Deck, cena de gameplay e log por quadro. Emulação não é port.

## Ciclo

`OBJETIVO → PLANEJAR → IMPLEMENTAR → ORÁCULO → CORRIGIR → PUBLICAR → PRÓXIMA TAREFA`; falha volta com o erro;
esgotou, registra bloqueio e segue em frente independente.
