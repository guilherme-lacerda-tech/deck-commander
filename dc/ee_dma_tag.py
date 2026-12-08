def decodificar(dados: bytes) -> dict:
    if len(dados) != 16:
        raise ValueError("Dados devem ter exatamente 16 bytes.")
    
    # Interpretar os 16 bytes como um único inteiro u64 em little-endian
    # Nota: O teste usa x.to_bytes(16, 'little') onde x é um u64.
    # Python int tem tamanho arbitrário, mas to_bytes(16) assume que o valor cabe em 64 bits.
    # O teste define x = 3|(5<<28)|(1<<31)|(0x120<<32).
    # 0x120 = 288. 288 * 2^32 = 1228928000.
    # 5 * 2^28 = 1342177280.
    # 1 * 2^31 = 2147483648.
    # 3.
    # Soma = 1228928000 + 1342177280 + 2147483648 + 3 = 4718592931.
    # Isso cabe em u64 (max ~1.8e19).
    
    try:
        valor = int.from_bytes(dados, 'little', signed=False)
    except OverflowError:
        raise ValueError("Dados excedem o tamanho de 64 bits.")

    # qwc: low 16 bits (bits 0-15)
    qwc = valor & 0xFFFF
    
    # ID: bits 28-30 (3 bits)
    # Shift right by 28, then mask with 7 (0b111)
    id_val = (valor >> 28) & 0x07
    
    # IRQ: bit 31
    irq = bool((valor >> 31) & 0x01)
    
    # SPR: bit 63
    spr = bool((valor >> 63) & 0x01)
    
    # Address: bits 32-62 (31 bits)
    # Shift right by 32, then mask with 0x7FFFFFFF (31 bits)
    addr = (valor >> 32) & 0x7FFFFFFF
    
    # Rejeitar se o endereço não for múltiplo de 16
    if addr % 16 != 0:
        raise ValueError("Endereço não é múltiplo de 16.")
    
    return {
        "qwc": qwc,
        "id": id_val,
        "addr": addr,
        "irq": irq,
        "spr": spr
    }
