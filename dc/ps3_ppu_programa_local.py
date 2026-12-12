def executar_programa(codigo: bytes, regs: list[int], memoria: bytes, limite: int = 4096) -> dict:
    if not isinstance(codigo, bytes):
        raise ValueError("código deve ser bytes")
    if len(codigo) == 0:
        raise ValueError("código vazio")
    if len(codigo) % 4 != 0:
        raise ValueError("código truncado")

    if isinstance(limite, bool) or not isinstance(limite, int) or limite < 1 or limite > 4096:
        raise ValueError("limite inválido")

    if not isinstance(regs, list) or len(regs) != 32:
        raise ValueError("regs deve ter exatamente 32 registradores")

    for r in regs:
        if isinstance(r, bool) or not isinstance(r, int) or r < 0 or r >= 2**64:
            raise ValueError("registradores devem ser inteiros não negativos em 0..2**64-1")

    if not isinstance(memoria, bytes):
        raise ValueError("memoria deve ser bytes")
    if len(memoria) > 65536:
        raise ValueError("memória acima de 65536 bytes")

    pc = 0
    steps = 0
    new_regs = regs[:]
    new_memoria = bytearray(memoria)

    while pc < len(codigo):
        if steps >= limite:
            raise ValueError("limite excedido")

        instruction = int.from_bytes(codigo[pc:pc+4], 'big')
        pc_instr = pc
        pc += 4
        steps += 1

        opcode = (instruction >> 26) & 0x3F

        if opcode == 14:  # ADDI
            rt = (instruction >> 21) & 0x1F
            ra = (instruction >> 16) & 0x1F
            imm = instruction & 0xFFFF
            if imm & 0x8000:
                imm -= 0x10000
            base = new_regs[ra] if ra != 0 else 0
            new_regs[rt] = (base + imm) & 0xFFFFFFFFFFFFFFFF

        elif opcode == 15:  # ADDIS
            rt = (instruction >> 21) & 0x1F
            ra = (instruction >> 16) & 0x1F
            imm = instruction & 0xFFFF
            if imm & 0x8000:
                imm -= 0x10000
            imm <<= 16
            base = new_regs[ra] if ra != 0 else 0
            new_regs[rt] = (base + imm) & 0xFFFFFFFFFFFFFFFF

        elif opcode == 18:  # BRANCH
            imm26 = instruction & 0x03FFFFFF
            if imm26 & 0x02000000:
                imm26 -= 0x04000000
            target = pc_instr + imm26
            if target < 0 or target >= len(codigo) or target % 4 != 0:
                raise ValueError("branch inválido")
            pc = target

        elif opcode == 24:  # ORI
            rs = (instruction >> 21) & 0x1F
            ra = (instruction >> 16) & 0x1F
            imm = instruction & 0xFFFF
            src = new_regs[rs]
            new_regs[ra] = (src | imm) & 0xFFFFFFFFFFFFFFFF

        elif opcode == 25:  # ORIS
            rs = (instruction >> 21) & 0x1F
            ra = (instruction >> 16) & 0x1F
            imm = instruction & 0xFFFF
            imm <<= 16
            src = new_regs[rs]
            new_regs[ra] = (src | imm) & 0xFFFFFFFFFFFFFFFF

        elif opcode == 26:  # XORI
            rs = (instruction >> 21) & 0x1F
            ra = (instruction >> 16) & 0x1F
            imm = instruction & 0xFFFF
            src = new_regs[rs]
            new_regs[ra] = (src ^ imm) & 0xFFFFFFFFFFFFFFFF

        elif opcode == 27:  # XORIS
            rs = (instruction >> 21) & 0x1F
            ra = (instruction >> 16) & 0x1F
            imm = instruction & 0xFFFF
            imm <<= 16
            src = new_regs[rs]
            new_regs[ra] = (src ^ imm) & 0xFFFFFFFFFFFFFFFF

        elif opcode == 32:  # LWZ
            rt = (instruction >> 21) & 0x1F
            ra = (instruction >> 16) & 0x1F
            d = instruction & 0xFFFF
            if d & 0x8000:
                d -= 0x10000
            base_addr = 0 if ra == 0 else new_regs[ra]
            addr = base_addr + d
            if addr % 4 != 0:
                raise ValueError("desalinhamento")
            if addr < 0 or addr + 4 > len(new_memoria):
                raise ValueError("acesso fora dos limites")
            value = int.from_bytes(new_memoria[addr:addr+4], 'big')
            new_regs[rt] = value

        elif opcode == 36:  # STW
            rs = (instruction >> 21) & 0x1F
            ra = (instruction >> 16) & 0x1F
            d = instruction & 0xFFFF
            if d & 0x8000:
                d -= 0x10000
            base_addr = 0 if ra == 0 else new_regs[ra]
            addr = base_addr + d
            if addr % 4 != 0:
                raise ValueError("desalinhamento")
            if addr < 0 or addr + 4 > len(new_memoria):
                raise ValueError("acesso fora dos limites")
            value = new_regs[rs] & 0xFFFFFFFF
            new_memoria[addr:addr+4] = value.to_bytes(4, 'big')

        else:
            raise ValueError("opcode desconhecido")

    return {
        'regs': new_regs,
        'memoria': bytes(new_memoria),
        'pc': pc,
        'passos': steps
    }
