def executar(instruction, regs):
    if len(regs) != 32:
        raise ValueError("regs deve ter exatamente 32 registradores")
    
    opcode = (instruction >> 26) & 0x3F
    if opcode != 14:
        raise ValueError("Apenas instruções ADDI (opcode 14) são suportadas")
    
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
