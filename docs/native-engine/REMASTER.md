# Commander Remaster — integrado ao Native Engine (registrado em 30/11)

Diretriz completa do dono: `DIRETRIZ_REMASTER.md`. Regra central: remaster SÓ sobre port nativo (nunca emulador como
execução), no MESMO projeto/árvore de dependências do port, avaliado por padrão em cada pedido de port; baseline
nativa fiel sempre preservada e separada; publicação estável só com o nativo certificado.

## Etapa 1 — a "meia hora" do God of War, com os dados reais (30/11)
| Item | Fato |
|---|---|
| Título/edição | God of War (PS2) NTSC-U, executável `SCUS_973.99` sha1 `6ab75f15…`, disco dublado do dono (ISO remontado) |
| Estratégia | port da COMUNIDADE (github.com/igormcsouza/god-of-war-recomp, GPL-3.0) sobre PS2Recomp — não é port gerado por nós |
| O que os 32 min foram | build do runtime + recompilação estática de 6.414 funções para C++ + compilação (12 threads, 90 min de CPU) |
| O que NÃO estava incluído | captura dos microprogramas VU1/IRX, build final, primeira execução, gameplay, certificação |
| Evidência | `~/native/gow-build.log` (WSL), `docs/native-engine/PILOTO_GOW.md` |
Conclusão: 32 min = "geração do executável a partir de port existente", nunca "port completo validado"; não se
repete automaticamente em outro jogo.

## Onde o Remaster encaixa no que já existe (sem duplicar)
| Remaster precisa de | Já existe / onde entra |
|---|---|
| Fila, estados, evidências, gate | `dc/native/` (Codex): acrescentar ETAPAS de remaster na mesma fila e dimensão "edição" (Native/Enhanced/Remastered) |
| Escalonador CPU/GPU | `dc/native/recursos.py` (etapa 4 do Codex) — remaster usa a GPU enquanto o build usa a CPU |
| Tradução/dublagem | `dc/traducao/` (comunidade + IA) — o port lê do disco do dono, então a dublagem já vai junto |
| IA local | Ollama medido (`IA_LOCAL_BENCH.md`); remaster precisa de modelos de imagem/vídeo/áudio (avaliar licença) |
| Play | bloco "Port nativo" (etapa 2 do Codex) ganha seletor de edição |

## Primeiro alvo prático (quando o GoW nativo rodar)
O port da comunidade já tem **resolução interna ajustável (1080p padrão)** e 16:9 no runtime: a "Enhanced" mais barata
é medir 720p/800p × 1080p de render no Deck (60 FPS?) — melhoria real sem tocar em recurso. Texturas/vídeos/áudio
(GPU do Acer) vêm depois, com cache por conteúdo e comparação lado a lado com capturas reais.
