# Continuidade do Deck Commander

> **Diretriz permanente de uso pessoal (13/12/2026, ordem do proprietário):** o Deck Commander é de uso
> pessoal. Priorize funcionar, simplicidade e autonomia; sem cadastros redundantes, confirmações repetidas,
> preenchimento manual do que a fonte fornece, dependência obrigatória de catálogo específico ou bloqueio por
> dado desatualizado. Mantenha só integridade, proteção de dados, credenciais, isolamento dos aparelhos,
> procedência autorizada e rollback; risco não crítico = avisar e seguir. Texto completo:
> `docs/DIRETRIZ_USO_PESSOAL.md`. Vale para Claude, Codex, IAs locais e Empresa Virtual.

> **Coordenação Codex ↔ Claude (12/12/2026, ordem do proprietário):** o Codex
> cuida de ports, runtimes, compilação e primeiros builds; o Claude cuida da
> Empresa Virtual, CI, Commander Remaster e UX. Antes de editar arquivo
> compartilhado use `python -m dc.native.coordenacao reivindicar codex <caminhos>`;
> entregue cada build executável em `coordenacao/handoff/entrada/`. Protocolo:
> `docs/COORDENACAO_CODEX_CLAUDE.md`. Esta ordem substitui a pausa global abaixo.

> **PAUSA GLOBAL — EMPRESA VIRTUAL (03/12/2026):** por ordem explícita do
> proprietário, toda fila de produto (incluindo Native Engine, GoW, remaster,
> Commander Play e P0-NOME) está suspensa. A única fila autorizada é a
> implantação da Empresa Virtual. Não retome backlog, automação ou experimento
> de produto sem nova autorização explícita. Fonte canônica:
> `Deck_Commander_Empresa_Virtual_Estatuto_e_Prompt_Codex.txt`, hash e estado
> registrados em `docs/execution/EXECUTION_STATE.json`.

> **Independência de fornecedor (03/12/2026):** a Empresa Virtual não pertence
> ao Codex, Claude Code ou a um modelo local. O catálogo canônico está em
> `config/empresa/perfis.json` e o estado auditável é mantido pelo núcleo
> `dc.empresa_virtual`. `AGENTS.md`, `CLAUDE.md` e `LOCAL_AI.md` são somente
> adaptadores; não podem duplicar contratos nem reativar produto. Uma lease
> persistente de Engenheiro-Chefe impede duas lideranças escritoras simultâneas.

> **Adendo 03 — validação organizacional (03/12/2026):** a qualificação de
> perfis não prova a empresa como equipe. Antes do estado final, execute e
> registre pilotos ORG com contratos pré-definidos, oráculos separados,
> revisores independentes e comparação controlada. Não alegue superioridade
> organizacional sem medição. Fonte e hash em
> `docs/governance/ADENDO_03_VALIDACAO_ORGANIZACIONAL.md`.

> **Diretriz vigente (02/12/2026):** `docs/governance/DIRETRIZES_PERMANENTES.md`
> prevalece sobre este e outros históricos conflitantes. A retomada do Codex é
> permitida apenas pelo mecanismo seguro e explicitamente vinculado descrito
> nesse documento; não reative automações antigas nem conecte chats da aplicação
> a sessões sem associação oficial verificável.

Consulte `docs/execution/PLANO_MESTRE_2026-12-02.md` antes de escolher a próxima
atividade. Os textos abaixo preservam decisões e evidências anteriores, mas não
reduzem a definição atual de Remastered a desempenho, upscale ou emulação.

A cada 30 minutos, releia as 24 seções da ordem de execução anexada a esta conversa. Uma cópia integral está em `docs/execution/ORDEM_DE_EXECUCAO.md`. Compare os critérios da ordem e do Documento Mestre com a matriz, as evidências e o código. Use `docs/execution/EXECUTION_STATE.json` para localizar o ponto de retomada e execute a próxima pendência da fila na mesma rodada.

A regressão de abertura do DMC3 foi corrigida no Deck em 27/11/2026 e publicada na release61158ce. O jogo abriu pelo Steam e os22 hashes de saves/cartões de memória foram preservados. Não repita abertura ou fechamento do jogo para esse reparo concluído. Retome P0-NOME no PC/VM, preservando a proteção do atualizador e as alterações locais em andamento.

A decisão anterior do usuário de 27/11/2026 torna obrigatória a prioridade P0-NOME. O usuário envia somente o nome do jogo, escolhe a plataforma quando necessário e o Commander pesquisa, baixa, verifica, importa e disponibiliza automaticamente. O usuário consegue iniciar esse fluxo sem enviar torrent ou link. Instale e valide na VM SteamOS com downloads reais de fontes autorizadas. As demais funcionalidades são secundárias até os critérios desse fluxo serem demonstrados, ressalvadas suas dependências e a preservação de dados.

1. Confira a branch, o último commit, o índice e as alterações locais. Preserve o trabalho iniciado.
2. Confira se a rodada anterior deixou testes, instalações ou outras operações em execução. Recolha o resultado disponível antes de repetir a operação.
3. Retome o requisito em andamento. Se depender exclusivamente do Steam Deck físico, registre a evidência que falta e avance para o próximo requisito executável no PC, na VM SteamOS ou no HomeLab local. O proprietário reconectou o Deck e autorizou corrigir a regressão de lançamento. Use o dispositivo para esse reparo com checkpoint e preservação dos dados; mantenha ensaios independentes no PC/VM.
4. Após cada mudança relevante, registre o comando, ambiente e resultado em TEST_EVIDENCE.md. Atualize EXECUTION_STATE.json com arquivos pendentes, etapa concluída, falha reproduzível ou próxima ação concreta.
5. Preserve saves, perfis manuais e credenciais. Execute ensaios de instalação e recuperação em cópias descartáveis. Só atribua validação física a uma medição feita no dispositivo correspondente.
