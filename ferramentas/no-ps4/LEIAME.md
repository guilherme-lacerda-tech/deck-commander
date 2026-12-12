# Nó PS4 — Garlic LLM como servidor de inferência

O PS4 (com Garlic LLM 1.22: Qwen3.5 9B e Ternary Bonsai 2.5 27B) entra como mais uma máquina de IA,
usada sozinha pelos agentes do Deck Commander e do GL Games. Ele só faz inferência; código, testes e
ferramentas continuam rodando no PC, no Deck e no PC auxiliar.

```
agentes DC / GL ──► gateway no PC (127.0.0.1:8091, API OpenAI) ──► PS4 :8080  (1 pedido por vez)
                                   │                            └─► Ollama do PC (se o PS4 cair)
                                   └─ fila · heartbeat · registro · roteador por papel
```

## Ligar (uma vez)

1. No PS4: abra o Garlic LLM, e na tela de chat aperte **L3** para ligar a API. Anote o endereço que aparece
   (`API · <ip>:8080`). Se ligar "Require a key", anote a chave.
2. No PC, dentro de `C:\dev\dc-consolida`:

```powershell
python -m dc.no_ps4 descobrir
```
   (ou `python -m dc.no_ps4 configurar --endereco http://<ip-do-ps4>:8080`)

```powershell
python -m dc.no_ps4 definir-chave
```
   Você digita a chave; ela é cifrada com a DPAPI do Windows em `%LOCALAPPDATA%\no-ps4\chave.dpapi`.
   Nunca vai para o repositório, nem para os logs.

```powershell
python -m dc.no_ps4 sondar
```
   Consulta `/health`, `/v1/models` e `/openapi.json` e mostra os modelos que o console está servindo.

3. Deixe o gateway rodando:

```powershell
python -m dc.no_ps4 servir
```

4. Prova antes de dar responsabilidade (sem `--aplicar` só mede):

```powershell
python -m dc.no_ps4_bench --aplicar
```

## O que o gateway garante

| Pedido do dono | Como |
|---|---|
| uma inferência por vez | um único despachante por console; o PS4 nunca recebe dois pedidos |
| não trocar de modelo à toa | a fila atende primeiro tudo do modelo carregado; só troca se o outro esperar > 10 min (ou pedido do DC > 2 min) |
| DC e GL sem conflito | cabeçalho `X-Projeto`: `dc` passa na frente de `gl`; os dois usam a mesma fila |
| PS4 desligado | heartbeat a cada 15 s; pedido vai para o Ollama do PC (`ollama_reserva`) e volta ao PS4 sozinho quando ele responde |
| console ocupado por você (teclado, voz) | respeita o 503 + `Retry-After` do Garlic e espera |
| registro de desempenho | `%LOCALAPPDATA%\no-ps4\desempenho.jsonl` (espera, duração, tok/s, backend), `heartbeat.jsonl`, `trocas.jsonl`, `desvios.jsonl`, `estado.json` |
| chave segura | DPAPI; os logs mascaram a chave |
| Ollama intacto | nada da integração atual com o Ollama mudou; o gateway fala com ele pela API OpenAI que o próprio Ollama oferece |

## Modelos no gateway

- `ps4-9b`, `ps4-27b`: direto no console (com reserva no Ollama).
- `ollama:<tag>`: direto no Ollama, pela mesma fila de registro.
- `auto:<papel>` (`codigo`, `revisao`, `raciocinio`, `ferramentas`, `traducao`, `pesquisa`): o roteador usa
  `competencias.json`. **Sem benchmark aprovado, o papel fica no Ollama como hoje.** Com aprovação, usa o
  PS4 enquanto a fila estimada dele for menor que 5 min; senão, cai para o próximo aprovado.

## Benchmark (`dc/no_ps4_bench.py`)

Roda cada modelo inteiro antes do próximo (sem trocas), pelo mesmo gateway que os agentes usam:
velocidade (tok/s), raciocínio (respostas exatas), programação (código rodado contra testes escondidos,
só se passar por um filtro de segurança), revisão (bug plantado na linha certa), chamada de ferramentas,
tradução com marcadores, e as provas da Empresa Virtual (`empresa_lab`: B02, G02, D15).
Aprovação = nota ≥ à da IA titular do papel **e** ≥ 0,6, medida no PS4 de verdade (se a prova caiu para o
Ollama, não vale). Relatórios em `%LOCALAPPDATA%\no-ps4\bench\`.

## Quem usa

- Tradução do Deck Commander: provedor `no_ps4` na cadeia (`dc/traducao/ia.py`), pulado se o gateway não responder.
- GL Games: `LOTE_GATEWAY=http://127.0.0.1:8091` no `ia-local/executar_lote.py` (padrão continua Ollama direto).
- Qualquer agente em Python: `from dc.no_ps4 import perguntar; perguntar("revisao", codigo)`.

Testes: `python -m pytest tests/test_no_ps4.py` (PS4 falso com 503, recarga de modelo e queda).
