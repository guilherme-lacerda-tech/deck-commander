# Empresa Virtual — como delegar trabalho às IAs (Codex, Claude, dono)

A Empresa Virtual é UMA fila (`dc/native/fila.py`) atendida pelo worker do PC (slots `ollama`, `ps4` = Garlic,
`nuvem` = IAs gratuitas). Desde 12/12 ela atende dois projetos:

| Empresa | Frentes | Repositório |
|---|---|---|
| Deck Commander (cota padrão 60%) | `dc-produto`, `dc-ports`, `dc-traducao`, `dc-remaster` | `C:/dev/dc-retomada` |
| GL Games (cota padrão 40%) | `gl-roblox`, `gl-uefn` | `C:/dev/gl-game-factory` |

Cotas são indicativas e dinâmicas (`dc/native/projetos.py`): a empresa mais abaixo da cota nas últimas 6 h leva a
próxima reserva; sem tarefa pronta ela não segura recurso; nada em andamento é interrompido. O dono muda as cotas no
Commander Web → Empresa Virtual (60/40, 70/30, 50/50, 40/60) ou em `<base>/estado/native/projetos.json`.

## Delegar (CLI)

```powershell
cd C:\dev\dc-retomada
python -m tools.empresa_tarefas pedir --frente dc-ports --etapa DELEG-GTF-PITCH --saida dc/gtf_pitch.py --spec C:\tmp\spec.md --oraculo C:\tmp\test_pitch.py --ia nuvem --prioridade 60 --solicitante codex
python -m tools.empresa_tarefas status --solicitante codex
python -m tools.empresa_tarefas resultado <id ou prefixo>
python -m tools.empresa_tarefas cancelar <id>
```

Exemplo funcional (spec + oráculo):

`spec.md`
```
Crie dc/gtf_pitch.py com pitch(largura: int, bpp: int) -> int: bytes por linha alinhados a 4.
```
`test_pitch.py`
```python
from dc.gtf_pitch import pitch

def test_pitch_alinha():
    assert pitch(3, 8) == 4
    assert pitch(4, 32) == 16
```

Pela API Python: `tools.empresa_tarefas.pedir(base, repo, frente=..., etapa=..., saida=..., spec=..., oraculo=...)`.

## O que acontece
1. Spec e oráculo vão para `specs/delegadas/` e `tests/test_deleg_*.py` (commit "Delega …") e para os slots.
2. A tarefa entra na fila com `frente`, solicitante, repositório e testes.
3. O worker gera o módulo e roda o oráculo ISOLADO (WSL + bubblewrap: sem HOME, sem rede, repositório só-leitura).
4. Aprovado → `<base>/aprovados/<id>/`. O publicador integra só depois do PORTÃO: nenhuma função existente removida
   e suíte completa sem falha nova; recusas ficam em `<base>/estado/recusas-portao.jsonl` (`resultado` mostra).

## Regras
- O oráculo é congelado: mudá-lo = nova etapa (a CLI recusa).
- Oráculo sem rede, subprocess ou caminhos pessoais. Saída: `dc/…` (Deck Commander) ou `tools/…` (GL Games).
- `tools/delegar.py` é a ferramenta antiga, síncrona (roda o teste fora do sandbox): não use para código de IA.

## QA físico → correção automática
O bot do Deck (agente autorizado) roda as 9 jornadas (`dc/qa_jornadas.py`) a cada 2 h sem jogo aberto. A ponte do PC
(`dc/native/status_deck.puxar_qa`) só LÊ o resultado, sanitiza (IPs, caminhos, e-mails, tokens) e grava
`<base>/ci/qa_jornadas.json`. Cada jornada falha vira necessidade `qa` (`dc/native/necessidades.py`): uma IA propõe
módulo/função e testes; os testes só valem se FALHAREM hoje no sandbox (reproduzem a falha) e a regressão do módulo
passar. Daí segue o fluxo normal (implementação isolada → portão → publicação) e a próxima rodada no Deck revalida.
Se o Deck estiver reservado (jogo em teste), só a rodada física espera; o resto continua.

## Escalonamento, recuperação e autoria (correções de 13/12/2026)

- **Escada de escalonamento** (`tools/recuperar_falhas.py`): cada falha tem causa classificada (infraestrutura,
  privacidade, interface, asserção, sintaxe, tempo). Infraestrutura/privacidade não gastam rodada; privacidade tira
  a nuvem da rota. A mesma falha (mesmo teste + mesma exceção) em 3 rodadas com 2+ modelos encerra a abordagem e a
  etapa vai à revisão -> replanejamento. Refação tem 2 tentativas (eram 4). O vigia bloqueia com 8 reprovações em
  24 h (eram 12) e registra o motivo no cancelamento; refação cancelada nunca fica órfã.
- **Último degrau — IA paga** (`tools/escalar_pago.py`, chamado pelo supervisor): critério bloqueado vai ao Codex
  só com cota oficial recente (governança), sessão < 75 % e semana < 90 %, 1 execução por vez, no máximo 1 a cada
  3 h e 2 vezes por critério. Worktree isolado; a entrega passa pelo oráculo original (integrador) e pela suíte
  completa (portão). Evidências em `<base>/escalonamento_pago/`.
- **Paradas**: tarefa PAUSADA há mais de 6 h, sem drenagem e sem dependência pendente, volta para a fila;
  pendente para slot inexistente é reatribuída.
- **Portão**: linha de base e candidato rodam na MESMA cópia do commit (git archive); oráculo novo commitado
  durante a validação, ou edição não commitada de outra sessão, não vira falsa regressão.
- **Fila**: trava entre processos com espera de até 10 min (não mais o "Resource deadlock avoided" do msvcrt em
  10 s); leitura sem trava (gravação atômica); leitura momentaneamente bloqueada nunca vira fila vazia;
  ferramentas externas usam `fila.atualizar(paths, fn)`.
- **Autoria**: `tools/integrar_implementacoes.py --autor chatgpt|codex|claude` (ou arquivo `implementacoes/AUTOR`);
  o commit do portão diz "implementação Codex/ChatGPT/Claude" ou "IA local <modelo>" + trailer `Implementado-por:`.
  A checagem estática barra só chamadas proibidas que a implementação ACRESCENTA.
