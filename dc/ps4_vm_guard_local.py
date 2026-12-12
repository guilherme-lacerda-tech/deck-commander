def validar_segmentos(segmentos):
    if not isinstance(segmentos, list):
        raise ValueError("segmentos deve ser uma lista")
    
    if len(segmentos) > 4096:
        raise ValueError("Limite de 4096 segmentos excedido")
    
    valid_perms = {'r', 'w', 'x'}
    seen = set()
    intervals = []
    
    for seg in segmentos:
        if not isinstance(seg, (tuple, list)) or len(seg) != 3:
            raise ValueError("Cada segmento deve ser uma tupla de 3 elementos")
        
        addr, size, perms = seg
        
        if isinstance(addr, bool) or not isinstance(addr, int):
            raise ValueError("Endereço deve ser um inteiro não-booleano")
        
        if isinstance(size, bool) or not isinstance(size, int):
            raise ValueError("Tamanho deve ser um inteiro não-booleano")
        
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
        
        if (addr, size, perms) in seen:
            raise ValueError("Segmentos sobrepostos não permitidos")
        
        seen.add((addr, size, perms))
        intervals.append((addr, addr + size, perms))
    
    # Verificar sobreposição entre segmentos usando ordenação O(n log n)
    if intervals:
        sorted_intervals = sorted(intervals, key=lambda x: x[0])
        for i in range(1, len(sorted_intervals)):
            prev_addr, prev_end, _ = sorted_intervals[i - 1]
            curr_addr, curr_end, _ = sorted_intervals[i]
            
            # Verificar se há sobreposição (intervalos abertos)
            if curr_addr < prev_end:
                raise ValueError("Segmentos sobrepostos não permitidos")
    
    return True
