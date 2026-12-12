import re


def agrupar(nomes: list[str]) -> list[dict]:
    # Padrão 1: sufixo '.666' + 2 dígitos (ex: 'a.66600')
    # Padrão 2: sufixo '.' + 3 dígitos (ex: 'b.001')
    # Testar padrão 1 antes do padrão 2.
    
    # Dicionário para armazenar as partes por base
    bases = {}
    
    for nome in nomes:
        # Tentar padrão 1: '.666' + 2 dígitos
        m1 = re.match(r'^(.*)\.666(\d{2})$', nome)
        if m1:
            base = m1.group(1)
            indice = int(m1.group(2))
            if base not in bases:
                bases[base] = {'indices': {}, 'indices_inicial': 0}
            bases[base]['indices'][indice] = nome
            continue
        
        # Tentar padrão 2: '.' + 3 dígitos
        m2 = re.match(r'^(.*)\.(\d{3})$', nome)
        if m2:
            base = m2.group(1)
            indice = int(m2.group(2))
            if base not in bases:
                bases[base] = {'indices': {}, 'indices_inicial': 1}
            bases[base]['indices'][indice] = nome
            continue
    
    # Processar cada base
    resultado = []
    for base in sorted(bases.keys()):
        dados = bases[base]
        indices = dados['indices']
        indices_inicial = dados['indices_inicial']
        
        if not indices:
            continue
        
        # Ordenar partes pelo índice numérico crescente
        partes = [indices[i] for i in sorted(indices.keys())]
        
        # Determinar o maior índice encontrado
        maior_indice = max(indices.keys())
        
        # Encontrar índices ausentes no intervalo [indices_inicial .. maior_indice]
        faltando = []
        for i in range(indices_inicial, maior_indice + 1):
            if i not in indices:
                faltando.append(i)
        
        completo = len(faltando) == 0
        
        # Verificar conflito: se a string 'base' está presente na lista 'nomes'
        conflito = base in nomes
        
        resultado.append({
            'base': base,
            'partes': partes,
            'faltando': faltando,
            'completo': completo,
            'conflito': conflito
        })
    
    return resultado
