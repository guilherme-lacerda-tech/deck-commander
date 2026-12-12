# Coordenação Codex ↔ Claude (desde 12/12/2026)

Divisão: **Codex** = processamento de jogos, runtimes, ports, compilação, primeiros builds executáveis.
**Claude** = Empresa Virtual (planejador, worker, IAs), qualidade/CI, Commander Remaster, benchmarks, UX do Commander.

Estado compartilhado: `C:\dev\dc-consolida\work\retomada-local\coordenacao\` (módulo `dc.native.coordenacao`).

| Arquivo | Uso |
|---|---|
| `reivindicacoes.json` | quem está editando quais caminhos do repo; expira sozinha |
| `recursos.json` | reserva exclusiva de `ollama`, `ps4`, `nuvem`, `deck`, `gpu`; o worker das IAs respeita |
| `areas.json` | áreas padrão (`codex`: `dc/ps4/`, `dc/ps3/`, `dc/ps3_*`, `dc/ps4_*`, `native/`, `tools/native/`); o planejador dinâmico não gera tarefa nelas |
| `handoff/entrada/*.json` | build executável entregue pelo Codex → Commander Remaster consome sozinho |
| `mural.jsonl` | avisos entre agentes |

## Comandos (rodar no repo)

```
python -m dc.native.coordenacao reivindicar codex dc/ps4/loader.py --horas 6 --motivo "port Bloodborne"
python -m dc.native.coordenacao reservar codex ollama --min 90 --motivo "compilação pesada"
python -m dc.native.coordenacao liberar codex
python -m dc.native.coordenacao estado
```

## Handoff de build (Codex → Remaster)

Gravar `handoff/entrada/<jogo>-<data>.json` (escrever em `.tmp` e renomear):

```json
{"jogo": "Bloodborne", "plataforma": "ps4", "versao": "01.09", "commit": "<sha>",
 "build": {"caminho_deck": "/home/deck/native/commander-bloodborne", "comando": ["./rodar.sh"],
           "cwd": "/home/deck/native/commander-bloodborne", "env": {}, "bench_s": 120},
 "executavel_confirmado": true, "dependencias": [], "logs": ["..."], "testes": {"...": "..."},
 "fps": {"medio": 41, "fonte": "MangoHud 120 s na cena X"}, "problemas": ["..."], "proximas_melhorias": ["..."],
 "ajustes": [{"nome": "escala 0.9", "tipo": "desempenho", "foco": "gpu", "env": {"BB_RES_SCALE": "0.9"},
              "porque": "GPU no limite"}]}
```

`comando` deve rodar o mesmo trecho reproduzível a cada execução (cena/save de benchmark), senão as comparações não valem.
`ajustes` = parâmetros reversíveis que o build aceita; o Remaster mede cada um contra o original e só aprova ganho medido.
O build original nunca é alterado; o perfil aprovado vai para `~/Games/Commander-Remaster/<id>/perfil.json`.

## Regras

- Antes de editar arquivo compartilhado: `reivindicar`; ao terminar: `liberar`.
- Publicação no GitHub: um agente por vez (`reservar <agente> deck` cobre a atualização do Deck).
- Não reiniciar o worker das IAs sem `python -m tools.drenar_e_reiniciar_worker`.
