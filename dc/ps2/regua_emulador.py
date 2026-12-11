def comparar(port, emulador):
    """
    Compara métricas de um port contra um emulador.
    
    Parâmetros:
    - port: dict com chaves 'escala', 'fps_medio', 'low_1pct', 'duracao_s', 'cena'
    - emulador: dict com as mesmas chaves
    
    Retorna:
    - dict com 'veredito' ('aprovado', 'reprovado', 'invalido') e 'motivos' (lista de str)
    """
    motivos = []
    
    # Verificar chaves obrigatórias
    chaves_obrigatorias = ['escala', 'fps_medio', 'low_1pct', 'duracao_s', 'cena']
    for chave in chaves_obrigatorias:
        if chave not in port or chave not in emulador:
            motivos.append(f"Chave obrigatória ausente: {chave}")
    
    if motivos:
        return {'veredito': 'invalido', 'motivos': motivos}
    
    # Verificar cenas idênticas
    if port['cena'] != emulador['cena']:
        motivos.append(f"Cenas diferentes: port='{port['cena']}', emulador='{emulador['cena']}'")
    
    # Verificar durações >= 60s
    if port['duracao_s'] < 60:
        motivos.append(f"Duração do port abaixo de 60s: {port['duracao_s']}s")
    if emulador['duracao_s'] < 60:
        motivos.append(f"Duração do emulador abaixo de 60s: {emulador['duracao_s']}s")
    
    # Verificar escala: port.escala >= emulador.escala
    if port['escala'] < emulador['escala']:
        motivos.append(f"Escala do port ({port['escala']}) menor que a do emulador ({emulador['escala']})")
    
    # Verificar FPS médio: port.fps_medio >= min(60, emulador.fps_medio) - 0.5
    fps_minimo = min(60, emulador['fps_medio']) - 0.5
    if port['fps_medio'] < fps_minimo:
        motivos.append(f"FPS médio do port ({port['fps_medio']}) abaixo do mínimo permitido ({fps_minimo})")
    
    # Verificar low 1pct: port.low_1pct >= emulador.low_1pct - 2
    if port['low_1pct'] < emulador['low_1pct'] - 2:
        motivos.append(f"Low 1pct do port ({port['low_1pct']}) abaixo do mínimo permitido ({emulador['low_1pct'] - 2})")
    
    if motivos:
        # Se há motivos, verificar se são de duração ou cena para retornar 'invalido'
        if any("Duração" in m for m in motivos) or any("Cenas diferentes" in m for m in motivos):
            return {'veredito': 'invalido', 'motivos': motivos}
        else:
            return {'veredito': 'reprovado', 'motivos': motivos}
    
    return {'veredito': 'aprovado', 'motivos': []}
