def exportar(malha):
    if not isinstance(malha, dict) or 'vertices' not in malha or 'faces' not in malha:
        raise ValueError('malha inválida')
    v = malha['vertices']
    f = malha['faces']
    if not isinstance(v, list) or not isinstance(f, list):
        raise ValueError('malha inválida')
    if len(v) > 100000 or len(f) > 100000:
        raise ValueError('malha excede limite')
    for p in v:
        if not isinstance(p, (tuple, list)) or len(p) != 3:
            raise ValueError('vértice inválido')
        if not all(isinstance(x, (int, float)) and x == x and abs(x) < float('inf') for x in p):
            raise ValueError('vértice não finito')
    for t in f:
        if not isinstance(t, (tuple, list)) or len(t) != 3:
            raise ValueError('face inválida')
        if any(not isinstance(i, int) or i < 0 or i >= len(v) for i in t):
            raise ValueError('índice de face inválido')
        if len(set(t)) != 3:
            raise ValueError('face com índices duplicados')
    r = []
    for p in v:
        r.append('v ' + ' '.join(format(x, '.9g') for x in p))
    for t in f:
        r.append('f ' + ' '.join(str(i+1) for i in t))
    return '\n'.join(r) + '\n'
