# Commander Remaster — integrado ao Native Engine (registrado em 30/11)

> **Atualização de status (02/12/2026):** a diretriz canônica é
> `../governance/DIRETRIZES_PERMANENTES.md`. O runtime de recompilação usado
> anteriormente não atingiu o padrão de jogabilidade/visual relatado pelo
> proprietário; é histórico experimental, não baseline aprovada. O trabalho
> segue pelo plano mestre com POC de cena real e modernização integrada.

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

## Primeiro processamento real — cinemáticas do God of War (30/11, rodando)
- Catálogo do disco do dono (`python -m dc.native.recursos_gow catalogo <iso>`): 955 recursos únicos —
  67 `.PSS` (2,76 GB) + 53 `.PSW` (2,2 GB) de vídeo MPEG-2 640×480 29,97 fps, 339 `.VPK` (1 GB, falas/música =
  a dublagem), 217 `.WAD` (490 MB, fases), 278 `.VAG` (efeitos).
- Extraídos UMA vez para staging com MANIFESTO: `D:\DeckCommander\native\remaster\gow1\videos` (disco intocado).
- `tools/native/remaster_videos.py`: Real-ESRGAN realesr-general-x4v3 (BSD-3, pesos oficiais sha256 8dc7edb9…) na
  RTX 3050 (PyTorch CUDA em venv separado `D:\DeckCommander\native\venv-remaster`) → 1440×1080 H.264, mesma duração.
  Medido: 6,4 quadros/s (27 s de vídeo em 2 min); todos os 118 ≈ 7 h. Cache por conteúdo em `saida-tv/cache.json`.
- Avaliação visual v1 (quadro lado a lado em `saida-tv/comparacao/`): remove blocos/ruído MPEG e limpa contornos;
  **suaviza textura** (rocha mais lisa que o original). Próxima versão: misturar com o modelo `wdn` (denoise 0,5) e
  comparar. Ainda NÃO integrado ao jogo: o port da comunidade decodifica o PSS do disco; usar vídeo HD exige o runtime
  ler arquivo externo (ponto de integração a criar).
