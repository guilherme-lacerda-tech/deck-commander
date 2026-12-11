def executar(instruction, regs):
    # Validação de instrução
    if not isinstance(instruction, int) or isinstance(instruction, bool):
        raise ValueError("instrução inválida")
    if instruction < 0 or instruction >= 2**32:
        raise ValueError("instrução inválida")
    
    # Validação de registradores
    if not isinstance(regs, list) or len(regs) != 32:
        raise ValueError("regs deve ter exatamente 32 registradores")
    
    for r in regs:
        if not isinstance(r, int) or isinstance(r, bool):
            raise ValueError("registradores devem ser inteiros não negativos em 0..2**64-1")
        if r < 0 or r >= 2**64:
            raise ValueError("registradores devem ser inteiros não negativos em 0..2**64-1")
    
    opcode = (instruction >> 26) & 0x3F
    
    if opcode == 14:  # ADDI
        rt = (instruction >> 21) & 0x1F
        ra = (instruction >> 16) & 0x1F
        imm = instruction & 0xFFFF
        
        # Extensão de sinal para 16 bits com sinal
        if imm & 0x8000:
            imm = imm | 0xFFFFFFFFFFFF0000
        else:
            imm = imm & 0xFFFF
        
        # Valor do registrador base (RA)
        base_value = regs[ra] if ra != 0 else 0
        
        # Aritmética modular 64 bits
        result = (base_value + imm) & 0xFFFFFFFFFFFFFFFF
        
        # Criar nova lista de registradores sem mutar a entrada
        new_regs = regs[:]
        new_regs[rt] = result
        
        return new_regs
    
    elif opcode == 15:  # ADDIS
        rt = (instruction >> 21) & 0x1F
        ra = (instruction >> 16) & 0x1F
        imm = instruction & 0xFFFF
        
        # Extensão de sinal para 16 bits com sinal
        if imm & 0x8000:
            imm = imm | 0xFFFFFFFFFFFF0000
        else:
            imm = imm & 0xFFFF
        
        # Deslocar imediato 16 bits à esquerda
        imm <<= 16
        
        # Valor do registrador base (RA)
        base_value = regs[ra] if ra != 0 else 0
        
        # Aritmética modular 64 bits
        result = (base_value + imm) & 0xFFFFFFFFFFFFFFFF
        
        # Criar nova lista de registradores sem mutar a entrada
        new_regs = regs[:]
        new_regs[rt] = result
        
        return new_regs
    
    elif opcode == 24:  # ORI
        rs = (instruction >> 21) & 0x1F
        ra = (instruction >> 16) & 0x1F
        imm = instruction & 0xFFFF
        
        # ORI lê sempre o valor do registrador RS, mesmo que RS=0
        source_value = regs[rs]
        
        # Aritmética modular 64 bits
        result = (source_value | imm) & 0xFFFFFFFFFFFFFFFF
        
        # Criar nova lista de registradores sem mutar a entrada
        new_regs = regs[:]
        new_regs[ra] = result
        
        return new_regs
    
    elif opcode == 25:  # ORIS
        rs = (instruction >> 21) & 0x1F
        ra = (instruction >> 16) & 0x1F
        imm = instruction & 0xFFFF
        
        # ORIS lê RS normalmente, mesmo se RS=0
        source_value = regs[rs]
        
        # Deslocar imediato 16 bits à esquerda
        imm <<= 16
        
        # Aritmética modular 64 bits
        result = (source_value | imm) & 0xFFFFFFFFFFFFFFFF
        
        # Criar nova lista de registradores sem mutar a entrada
        new_regs = regs[:]
        new_regs[ra] = result
        
        return new_regs
    
    elif opcode == 26:  # XORI
        rs = (instruction >> 21) & 0x1F
        ra = (instruction >> 16) & 0x1F
        imm = instruction & 0xFFFF
        
        # XORI lê RS normalmente, mesmo se RS=0
        source_value = regs[rs]
        
        # Aritmética modular 64 bits
        result = (source_value ^ imm) & 0xFFFFFFFFFFFFFFFF
        
        # Criar nova lista de registradores sem mutar a entrada
        new_regs = regs[:]
        new_regs[ra] = result
        
        return new_regs
    
    elif opcode == 27:  # XORIS
        rs = (instruction >> 21) & 0x1F
        ra = (instruction >> 16) & 0x1F
        imm = instruction & 0xFFFF
        
        # XORIS lê RS normalmente, mesmo se RS=0
        source_value = regs[rs]
        
        # Deslocar imediato 16 bits à esquerda
        imm <<= 16
        
        # Aritmética modular 64 bits
        result = (source_value ^ imm) & 0xFFFFFFFFFFFFFFFF
        
        # Criar nova lista de registradores sem mutar a entrada
        new_regs = regs[:]
        new_regs[ra] = result
        
        return new_regs
    
    else:
        raise ValueError("Apenas instruções ADDI (opcode 14), ADDIS (opcode 15), ORI (opcode 24), ORIS (opcode 25) e XORI (opcode 26) e XORIS (opcode 27) são suportadas")
