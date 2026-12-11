def validar_segmentos(segmentos):
    if not isinstance(segmentos, list):
        raise ValueError("segmentos deve ser uma lista")
    
    valid_perms = {'r', 'w', 'x'}
    seen = set()
    
    for seg in segmentos:
        if len(seg) != 3:
            raise ValueError("Cada segmento deve ser uma tupla de 3 elementos")
        
        addr, size, perms = seg
        
        if not isinstance(addr, int) or not isinstance(size, int):
            raise ValueError("Endereço e tamanho devem ser inteiros")
        
        if addr < 0 or size <= 0:
            raise ValueError("Endereço deve ser não-negativo e tamanho positivo")
        
        if addr > (2**64 - 1) or size > (2**64 - 1):
            raise ValueError("Endereço ou tamanho excede 64 bits")
        
        if addr + size > 2**64:
            raise ValueError("Overflow em endereço + tamanho")
        
        if not isinstance(perms, str):
            raise ValueError("Permissões devem ser string")
        
        if not perms or not set(perms).issubset(valid_perms):
            raise ValueError("Permissões inválidas")
        
        if len(set(perms)) != len(perms):
            raise ValueError("Permissões duplicadas")
        
        if 'w' in perms and 'x' in perms:
            raise ValueError("Permissão wx não permitida")
        
        seen.add((addr, size, perms))
    
    # Verificar sobreposição entre segmentos graváveis e executáveis
    for i in range(len(segmentos)):
        addr1, size1, perms1 = segmentos[i]
        for j in range(i + 1, len(segmentos)):
            addr2, size2, perms2 = segmentos[j]
            
            # Verificar se há sobreposição
            if addr1 < addr2 + size2 and addr2 < addr1 + size1:
                # Se um é gravável e o outro executável, rejeitar
                if 'w' in perms1 and 'x' in perms2:
                    raise ValueError("Sobreposição entre segmento gravável e executável")
                if 'w' in perms2 and 'x' in perms1:
                    raise ValueError("Sobreposição entre segmento gravável e executável")
    
    return True
