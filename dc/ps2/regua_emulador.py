def comparar(port, emulador):
    """
    Compara métricas de um port contra um emulador.

    Parâmetros:
    - port: dict com chaves 'escala', 'fps_medio', 'low_1pct', 'duracao_s', 'cena'
    - emulador: dict com as mesmas chaves

    Retorna:
    - dict com 'veredito' ('aprovado', 'reprovado', 'invalido') e 'motivos' (lista)
    """
    if not isinstance(port, dict) or not isinstance(emulador, dict):
        raise ValueError("port e emulador devem ser dicionários.")

    chaves_tipos = {
        'escala': lambda x: isinstance(x, int) and not isinstance(x, bool) and 1 <= x <= 4,
        'fps_medio': lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
        'low_1pct': lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
        'duracao_s': lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
        'cena': lambda x: isinstance(x, str),
    }

    for d, nome in [(port, 'port'), (emulador, 'emulador')]:
        for chave, check in chaves_tipos.items():
            if chave not in d:
                raise ValueError(f"Chave obrigatória '{chave}' ausente em {nome}.")
            if not check(d[chave]):
                raise ValueError(f"Tipo ou valor inválido para '{chave}' em {nome}.")

    # Validação de validade do teste
    motivos_invalidos = []
    if port['cena'] != emulador['cena']:
        motivos_invalidos.append(f"Cenas diferentes: port='{port['cena']}', emulador='{emulador['cena']}'")
    if port['duracao_s'] < 60:
        motivos_invalidos.append(f"Duração do port abaixo de 60s: {port['duracao_s']}s")
    if emulador['duracao_s'] < 60:
        motivos_invalidos.append(f"Duração do emulador abaixo de 60s: {emulador['duracao_s']}s")

    if motivos_invalidos:
        return {'veredito': 'invalido', 'motivos': motivos_invalidos}

    # Validação dos critérios de desempenho
    motivos_reprovado = []
    if port['escala'] < emulador['escala']:
        motivos_reprovado.append(
            f"Escala do port ({port['escala']}) menor que a do emulador ({emulador['escala']})"
        )

    fps_min = min(60.0, float(emulador['fps_medio'])) - 0.5
    if float(port['fps_medio']) < fps_min:
        motivos_reprovado.append(
            f"FPS médio do port ({port['fps_medio']}) abaixo do mínimo ({fps_min})"
        )

    low_min = float(emulador['low_1pct']) - 2.0
    if float(port['low_1pct']) < low_min:
        motivos_reprovado.append(
            f"Low 1pct do port ({port['low_1pct']}) abaixo do mínimo ({low_min})"
        )

    if motivos_reprovado:
        return {'veredito': 'reprovado', 'motivos': motivos_reprovado}

    return {'veredito': 'aprovado', 'motivos': []}
