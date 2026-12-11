def cobertura(importacoes, implementadas):
    # Agrupar chamadas por (biblioteca, nid) e somar as chamadas
    chamadas_agrupadas = {}
    for imp in importacoes:
        key = (imp['biblioteca'], imp['nid'])
        if key not in chamadas_agrupadas:
            chamadas_agrupadas[key] = 0
        chamadas_agrupadas[key] += imp['chamadas']

    # Calcular total de pares únicos
    total = len(chamadas_agrupadas)

    # Contar quantos pares estão cobertos
    cobertas = 0
    por_biblioteca = {}
    faltando = []

    for (biblioteca, nid), chamadas in chamadas_agrupadas.items():
        # Atualizar contagem por biblioteca
        if biblioteca not in por_biblioteca:
            por_biblioteca[biblioteca] = {'total': 0, 'cobertas': 0}
        por_biblioteca[biblioteca]['total'] += 1

        # Verificar se está implementado
        if biblioteca in implementadas and nid in implementadas[biblioteca]:
            por_biblioteca[biblioteca]['cobertas'] += 1
            cobertas += 1
        else:
            faltando.append((biblioteca, f'0x{nid:08X}', chamadas))

    # Calcular percentual
    percentual = round(cobertas / total * 100.0, 2) if total > 0 else 0.0

    # Ordenar faltando por chamadas desc, biblioteca asc, nid asc
    faltando.sort(key=lambda x: (-x[2], x[0], int(x[1], 16)))

    return {
        'total': total,
        'cobertas': cobertas,
        'percentual': percentual,
        'por_biblioteca': por_biblioteca,
        'faltando': faltando
    }
