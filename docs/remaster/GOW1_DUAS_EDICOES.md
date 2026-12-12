# God of War 1 — duas edições para comparação (decisão do dono, 05/12/2026)

> **Atualizado 05/12/2026:** sob a [diretriz da fábrica automatizada](../fabrica/DIRETRIZ_FABRICA_AUTOMATIZADA.md), a régua de 1–2 h é o orçamento de **produção** por jogo depois que a tecnologia existir, não o prazo de desenvolvimento da tecnologia.

| | Edição Rápida | Edição Perfeita |
|---|---|---|
| Régua | até 2 h de trabalho automático das IAs locais, sem mão humana | sem limite de tempo |
| Base | port nativo (PS2Recomp + recompilação comunitária), disco dublado do dono | a mesma |
| Meta | 60 FPS fixos no Deck + o mais bonito possível dentro da régua | 60 FPS fixos no Deck + o mais bonito possível |
| Proibido | emulador como motor da edição (só referência) | idem |

O dono joga as duas e compara. O resultado decide o modelo da fábrica para os próximos jogos.

## Regência
- **Claude:** especifica, revisa, testa e integra. Não escreve o grosso do código.
- **IAs locais** (Ollama: `qwen3-coder:30b` para código, `qwen2.5-coder:7b` para tarefas pequenas, `qwen2.5vl:7b` para avaliar imagem): mapeiam, escrevem e corrigem (aider ou scripts de fila).
- **PC auxiliar** (`ssh worker-aux`, Linux, 4 núcleos, sem GPU): compila o port e roda testes, para liberar este PC e a RTX 3050 para as IAs e o upscale.
- **Steam Deck:** só medição e validação (MangoHud, mesma cena).

## Ferramentas (uma vez; servem às duas edições e aos próximos jogos)
| # | Ferramenta | Onde mexe | Edição Rápida usa | Edição Perfeita usa |
|---|---|---|---|---|
| F1 | Base nativa a 60 FPS (VU1 traduzido, revisão dublada) | `ps2xRecomp/vu_translator`, `ps2xRuntime/lib/vu` | sim | sim |
| F2 | Renderizador moderno: resolução, widescreen, AA | `ps2xRuntime/lib/gs/gpu/gs_hw_backend`, `gs_host_present` | sim | sim |
| F3 | Troca de texturas por hash | `gs_texture_store` | pack rápido (modelo leve, prioridade por área de tela) | pack pesado, todas, com curadoria por IA de visão |
| F4 | Materiais e luz (normal/roughness, SSAO, bloom, tonemap, sombras) | shaders do backend | pós-processamento genérico | materiais por textura + luz ajustada por cena |
| F5 | Cinemáticas externas (PSS → MP4 HD) | hook de vídeo no runtime | upscale em tempo real no Deck | os 48 vídeos HD já prontos (Real-ESRGAN) |
| F6 | Patches widescreen/60 FPS da comunidade → runtime | `patches/` | sim | sim |
| F7 | Teste automático (roteiro do port + MangoHud + comparação de imagem) | `tests/`, Deck | amostra de cenas | campanha por capítulos |

## Ordem
1. F1 e o mapa do renderizador (F2–F5 dependem de saber onde ficam as texturas, a apresentação e a projeção).
2. F2 + F6, onde aparece a primeira diferença visível.
3. F3 + F5, onde nascem as duas edições.
4. F4 e F7.

## Estado do ponto de partida (lido em 05/12)
- O port nativo roda com o disco dublado (menu em PT-BR, cinemática, combate no navio). 395 microprogramas VU1 captados; build de 45 min, 0 erros.
- FPS medido só no notebook (17,3 de média, contaminado) e nunca no Deck com MangoHud.
- As 48 cinemáticas HD (TV 1440×1080 e Deck 1066×800) estão em `D:/DeckCommander/native/remaster/gow1/`.
