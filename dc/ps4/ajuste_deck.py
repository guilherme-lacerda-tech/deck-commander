def recomendar(log: str, nivel: str, fps_medio: float | None = None) -> dict:
    validos = ['medio', 'baixo', 'minimo']
    if nivel not in validos:
        raise ValueError(f"Nível inválido: {nivel}")

    log_lower = log.lower()

    # Regra 1: pressão de memória crítica ou erro de memória do dispositivo
    if ('texture cache: memory pressure' in log_lower and 'critical' in log_lower) or 'vk_error_out_of_device_memory' in log_lower:
        if nivel == 'minimo':
            return {'nivel': None, 'motivo': 'sem nivel'}
        elif nivel == 'medio':
            return {'nivel': 'baixo', 'motivo': 'memoria'}
        else:  # 'baixo'
            return {'nivel': 'minimo', 'motivo': 'memoria'}

    # Regra 2: FPS médio abaixo de 25
    if fps_medio is not None and fps_medio < 25:
        if nivel == 'minimo':
            return {'nivel': None, 'motivo': 'sem nivel'}
        elif nivel == 'medio':
            return {'nivel': 'baixo', 'motivo': 'fps'}
        else:  # 'baixo'
            return {'nivel': 'minimo', 'motivo': 'fps'}

    # Regra 3: manter nível atual
    return {'nivel': nivel, 'motivo': 'ok'}
