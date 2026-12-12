Implemente `comparar(port, emulador)` em `dc/ps2/regua_emulador.py`.
Retorne `{'veredito': 'invalido', 'motivos': [...]}` se cenas diferem ou qualquer `duracao_s < 60`.
Retorne `{'veredito': 'reprovado', 'motivos': [...]}` se: `port.escala < emulador.escala`, `port.fps_medio < min(60, emulador.fps_medio) - 0.5` ou `port.low_1pct < emulador.low_1pct - 2`.
Retorne `{'veredito': 'aprovado', 'motivos': []}` se todas as condições de aprovação forem satisfeitas.
Cada violação de métrica deve gerar exatamente um motivo específico.
