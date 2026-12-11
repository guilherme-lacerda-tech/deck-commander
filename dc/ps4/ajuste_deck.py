"""Módulo dc.ps4.ajuste_deck: recomendação de nível gráfico para Steam Deck."""

_NIVEIS = ['medio', 'baixo', 'minimo']
_ORDEM = {'medio': 0, 'baixo': 1, 'minimo': 2}


def recomendar(log: str, nivel: str, fps_medio: float | None = None) -> dict:
    """
    Recomenda ajuste de nível gráfico com base em log e FPS médio.

    Args:
        log: Log de execução (string).
        nivel: Nível atual ('medio', 'baixo' ou 'minimo').
        fps_medio: FPS médio opcional.

    Returns:
        dict com 'nivel' (str | None) e 'motivo' (str).

    Raises:
        ValueError: Se 'nivel' não é válido.
    """
    if nivel not in _NIVEIS:
        raise ValueError(f"Nível inválido: {nivel!r}. Deve ser um de {_NIVEIS}.")

    log_lower = log.lower()

    # Regra 1: pressão de memória crítica ou erro de memória de dispositivo
    if ('texture cache: memory pressure' in log_lower and 'critical' in log_lower) or \
       'vk_error_out_of_device_memory' in log_lower:
        idx = _ORDEM[nivel]
        if idx < 2:
            novo = _NIVEIS[idx + 1]
            return {'nivel': novo, 'motivo': 'memoria'}
        else:
            return {'nivel': None, 'motivo': 'sem nivel'}

    # Regra 2: FPS médio abaixo de 25
    if fps_medio is not None and fps_medio < 25:
        idx = _ORDEM[nivel]
        if idx < 2:
            novo = _NIVEIS[idx + 1]
            return {'nivel': novo, 'motivo': 'fps'}
        else:
            return {'nivel': None, 'motivo': 'sem nivel'}

    # Regra 3: manter nível atual
    return {'nivel': nivel, 'motivo': 'ok'}
