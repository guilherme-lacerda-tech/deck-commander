# Níveis de modernização e segundo jogo (decisão do dono, 05/12/2026)

Regra transversal: **60 FPS estáveis no Steam Deck em todos os níveis** ([premissa](DIRETRIZ_FABRICA_AUTOMATIZADA.md)). Nenhuma edição é entregue abaixo disso.
Cada nível inclui o anterior. Uma edição só é disponibilizada se estiver jogável do início ao fim e validada (adendo).

| Nível | Critérios para certificar |
|---|---|
| **Native** | executável nativo (sem emulador); jogável do início ao fim; 60 FPS; saves funcionando; controles completos no Deck; tradução PT-BR (comunidade primeiro) |
| **Enhanced** | + resolução interna alta, widescreen, anti-serrilhado; sem defeitos visuais introduzidos pelo aumento de resolução (ex.: listras/costuras) |
| **Remastered** | + texturas e cinemáticas em HD; iluminação e pós-processamento modernos |
| **Reconstructed** | + materiais modernos (PBR); cenários e personagens reconstruídos mantendo a identidade artística |
| **Definitive** | + avaliação estética aprovada e regressão completa da campanha |

Os critérios numéricos de cada linha (limiar de FPS mínimo, métrica de imagem, cobertura de testes) entram na auditoria tecnológica e são medidos pelo teste automático (roteiro de jogador + MangoHud/`GOW_PERF_DIAG` + comparação de imagem).

## Segundo jogo: God of War II
Mesmo estúdio e mesma base de motor do GoW1. Serve para provar o critério de sucesso da fábrica: o 2º jogo sai muito mais rápido que o 1º reaproveitando a tecnologia, sem regressão no 1º.
