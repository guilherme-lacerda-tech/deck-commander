def cobertura(importacoes, implementadas):
    # Validação de tipos para importacoes
    if not isinstance(importacoes, list):
        raise TypeError("importacoes deve ser uma lista")

    # Validação de tipos para implementadas
    if not isinstance(implementadas, dict):
        raise TypeError("implementadas deve ser um dicionário")

    # Validação dos itens em importacoes
    for imp in importacoes:
        if not isinstance(imp, dict):
            raise TypeError("Cada item em importacoes deve ser um dicionário")
        
        # Verificar chaves obrigatórias
        if 'biblioteca' not in imp or 'nid' not in imp or 'chamadas' not in imp:
            raise TypeError("Cada item em importacoes deve conter as chaves 'biblioteca', 'nid' e 'chamadas'")
        
        # Validação de tipo para biblioteca
        if not isinstance(imp['biblioteca'], str):
            raise TypeError("biblioteca deve ser uma string")
        
        # Validação de tipo para nid
        if not isinstance(imp['nid'], int):
            raise TypeError("nid deve ser um inteiro")
        
        # Validação de domínio para nid
        if imp['nid'] < 0 or imp['nid'] > (2**32 - 1):
            raise ValueError("nid deve estar no intervalo [0, 2^32-1]")
        
        # Validação de tipo para chamadas
        if not isinstance(imp['chamadas'], int):
            raise TypeError("chamadas deve ser um inteiro")
        
        # Validação de domínio para chamadas
        if imp['chamadas'] < 0:
            raise ValueError("chamadas deve ser não negativo")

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
