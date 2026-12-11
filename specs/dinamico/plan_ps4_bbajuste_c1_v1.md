Função `recomendar(log: str, nivel: str, fps_medio: float | None = None) -> dict` em `dc/ps4/ajuste_deck.py`.
Níveis gráficos válidos (do mais pesado ao mais leve): 'medio', 'baixo', 'minimo'.

Regras em ordem de prioridade:
1. Nível inválido (não está em ['medio', 'baixo', 'minimo']) -> lança `ValueError`.
2. Se log possui linha com 'Texture cache: memory pressure' contendo 'critical' (sem diferenciar maiúsculas), OU se log contém 'VK_ERROR_OUT_OF_DEVICE_MEMORY' -> baixar 1 nível com motivo contendo 'memoria'.
3. Senão, se `fps_medio is not None` e `fps_medio < 25` -> baixar 1 nível com motivo contendo 'fps'.
4. Senão -> manter nível atual e motivo 'ok'.

Ao baixar a partir do nível 'minimo': retorne `{'nivel': None, 'motivo': ...}` onde o motivo deve conter 'sem nivel'.
Retorno sempre possui a chave 'nivel' (`str | None`) e 'motivo' (`str`).
