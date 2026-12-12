def comparar(a, b):
    if not isinstance(a, dict) or not isinstance(b, dict):
        raise ValueError("Entradas devem ser dicionários.")
    
    campos = {}
    chaves = {'TITLE_ID', 'APP_VER', 'VERSION', 'TITLE', 'tamanho_eboot'}
    
    for chave in chaves:
        val_a = a.get(chave)
        val_b = b.get(chave)
        
        if val_a is None and val_b is None:
            estado = 'desconhecido'
        elif val_a is None or val_b is None:
            estado = 'diferente'
        elif val_a == val_b:
            estado = 'igual'
        else:
            estado = 'diferente'
        
        campos[chave] = {'a': val_a, 'b': val_b, 'estado': estado}
    
    mesma_edicao = False
    if campos['TITLE_ID']['estado'] == 'igual' and campos['APP_VER']['estado'] == 'igual':
        mesma_edicao = True
    
    return {'campos': campos, 'mesma_edicao': mesma_edicao}
