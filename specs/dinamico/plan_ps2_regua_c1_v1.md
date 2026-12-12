Função comparar(port, emulador) -> dict {'veredito': 'aprovado'|'reprovado'|'invalido', 'motivos': [str]}
Requisitos:
- mesmas cenas e durações >= 60s
- port.escala >= emulador.escala
- port.fps_medio >= min(60, emulador.fps_medio) - 0.5
- port.low_1pct >= emulador.low_1pct - 2
Aprovado se todos os critérios satisfeitos, senão reprovado ou invalido
