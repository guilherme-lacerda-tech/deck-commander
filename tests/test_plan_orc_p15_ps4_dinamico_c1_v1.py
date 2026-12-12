import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps4.dinamico import ler
    import inspect, pathlib, tempfile
    _src = '# tests/test_orc15_dinamico.py\nimport struct\n\nimport pytest\n\nfrom dc.ps4.dinamico import ler\n\n\n# Fonte: shadPS4, src/core/loader/elf.h\n# https://github.com/shadps4-emu/shadPS4/blob/main/src/core/loader/elf.h\n# Tags com seus nomes completos; dependências preservadas em needed.\ndef test_tags_dinamicas():\n    entradas = [\n        (0x61000015, 0x100, "DT_SCE_IMPORT_LIB"),\n        (0x61000013, 0x200, "DT_SCE_EXPORT_LIB"),\n        (0x61000035, 0x300, "DT_SCE_STRTAB"),\n        (0x61000037, 0x400, "DT_SCE_STRSZ"),\n        (0x61000039, 0x500, "DT_SCE_SYMTAB"),\n        (0x6100003F, 0x600, "DT_SCE_SYMTABSZ"),\n        (0x61000029, 0x700, "DT_SCE_JMPREL"),\n        (0x6100002D, 0x800, "DT_SCE_PLTRELSZ"),\n        (0x6100002F, 0x900, "DT_SCE_RELA"),\n        (0x61000031, 0xA00, "DT_SCE_RELASZ"),\n        (0x61000025, 0xB00, "DT_SCE_HASH"),\n        (0x0000000C, 0x123456789ABCDEF0, "DT_INIT"),\n        (0x0000000D, 0xD00, "DT_FINI"),\n    ]\n    dados = b"".join(\n        struct.pack("<qQ", tag, valor)\n        for tag, valor, _ in entradas\n    ) + struct.pack("<qQ", 0, 0)\n\n    assert ler(dados) == {\n        "needed": [],\n        "tags": {nome: valor for _, valor, nome in entradas},\n    }\n\n\ndef test_needed_repetido_e_dt_null():\n    valores = [0x123456789ABCDEF0, 0xFEDCBA9876543210, 7]\n    dados = b"".join(\n        struct.pack("<qQ", 0x6100000F, v) for v in valores\n    )\n    dados += struct.pack("<qQ", 0, 0)\n    dados += struct.pack("<qQ", 0x6100000F, 999)\n    dados += struct.pack("<qQ", 0x0000000C, 888)\n\n    resultado = ler(dados)\n    assert resultado["needed"] == valores\n    assert "DT_INIT" not in resultado["tags"]\n    assert ler(struct.pack("<qQ", 0, 0)) == {\n        "needed": [], "tags": {}\n    }\n\n\ndef test_tamanho_invalido():\n    for dados in (b"\\x00" * 15, b"\\x00" * 17):\n        with pytest.raises(ValueError):\n            ler(dados)\n\n\ndef test_ausencia_dt_null():\n    with pytest.raises(ValueError):\n        ler(struct.pack("<qQ", 0x61000035, 100))\n    with pytest.raises(ValueError):\n        ler(b"")'
    _ns = {}
    exec(compile(_src, '<oraculo importado test_orc15_dinamico.py>', 'exec'), _ns)
    _f = _ns['test_tags_dinamicas']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})
