Função: resumir(texto: str, minimo_s: float = 60.0) -> dict
Localiza a linha de cabeçalho contendo as colunas 'fps' e 'frametime' (em qualquer linha do CSV).
Se nenhuma linha de cabeçalho válida for encontrada, levanta ValueError.
Extrai amostras a partir das linhas subsequentes ao cabeçalho.
Se a coluna 'cpu_temp' não estiver presente, 'cpu_temp_max' deve ser None; caso contrário, o valor máximo.
Se a coluna 'gpu_temp' não estiver presente, 'gpu_temp_max' deve ser None; caso contrário, o valor máximo.
Métricas calculadas (arredondadas a 2 casas decimais):
- 'duracao_s': (elapsed_ultimo - elapsed_primeiro) / 1e9
- 'fps_medio': média de (1000 / frametime)
- 'frametime_p99_ms': valor no índice math.ceil(0.99 * n) - 1 da lista de frametimes ordenada
- 'low_1pct': 1000 / frametime_p99_ms
- 'valido': True se duracao_s >= minimo_s e amostras >= 100; caso contrário False com 'motivo' preenchido.
