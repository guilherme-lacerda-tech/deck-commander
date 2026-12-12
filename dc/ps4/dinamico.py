import struct

def ler(dados: bytes) -> dict:
    if len(dados) % 16 != 0:
        raise ValueError("Dados não são múltiplo de 16 bytes")

    needed = []
    tags = {}

    for i in range(0, len(dados), 16):
        tag, valor = struct.unpack("<qQ", dados[i:i+16])
        if tag == 0:
            break
        if tag == 0x6100000F:
            needed.append(valor)
        elif tag in (
            0x61000015, 0x61000013, 0x61000035, 0x61000037,
            0x61000039, 0x6100003F, 0x61000029, 0x6100002D,
            0x6100002F, 0x61000031, 0x61000025, 0x0000000C,
            0x0000000D
        ):
            tag_names = {
                0x61000015: "DT_SCE_IMPORT_LIB",
                0x61000013: "DT_SCE_EXPORT_LIB",
                0x61000035: "DT_SCE_STRTAB",
                0x61000037: "DT_SCE_STRSZ",
                0x61000039: "DT_SCE_SYMTAB",
                0x6100003F: "DT_SCE_SYMTABSZ",
                0x61000029: "DT_SCE_JMPREL",
                0x6100002D: "DT_SCE_PLTRELSZ",
                0x6100002F: "DT_SCE_RELA",
                0x61000031: "DT_SCE_RELASZ",
                0x61000025: "DT_SCE_HASH",
                0x0000000C: "DT_INIT",
                0x0000000D: "DT_FINI"
            }
            tags[tag_names[tag]] = valor
    else:
        raise ValueError("Buffer não contém DT_NULL")

    return {"needed": needed, "tags": tags}
