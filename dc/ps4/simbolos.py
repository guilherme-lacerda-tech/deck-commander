import struct

BIND_MAP = {
    0: "LOCAL",
    1: "GLOBAL",
    2: "WEAK",
}

TYPE_MAP = {
    0: "NOTYPE",
    1: "OBJECT",
    2: "FUNC",
    6: "TLS",
}


def ler(symtab: bytes, strtab: bytes) -> list[dict]:
    """Interpreta tabelas de símbolos ELF64 (24 bytes por entrada)."""
    if len(symtab) % 24 != 0:
        raise ValueError("Tamanho invalido da tabela de simbolos")

    resultado = []
    for offset in range(0, len(symtab), 24):
        st_name, st_info, _other, st_shndx, st_value, st_size = struct.unpack(
            "<IBBHQQ", symtab[offset : offset + 24]
        )

        if st_name >= len(strtab):
            raise ValueError(f"Offset de string {st_name} fora de strtab")

        end = strtab.find(b"\x00", st_name)
        if end == -1:
            raise ValueError(f"String nao terminada a partir do offset {st_name}")

        nome = strtab[st_name:end].decode("utf-8", errors="replace")
        bind = BIND_MAP.get(st_info >> 4, str(st_info >> 4))
        tipo = TYPE_MAP.get(st_info & 0x0F, str(st_info & 0x0F))

        resultado.append(
            {
                "nome": nome,
                "valor": st_value,
                "tamanho": st_size,
                "bind": bind,
                "tipo": tipo,
                "shndx": st_shndx,
            }
        )

    return resultado
