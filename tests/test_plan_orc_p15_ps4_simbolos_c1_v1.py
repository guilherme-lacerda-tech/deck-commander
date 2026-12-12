import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps4.simbolos import ler
    import inspect, pathlib, tempfile
    _src = '# tests/test_orc15_simbolos.py\nimport struct\n\nimport pytest\n\nfrom dc.ps4.simbolos import ler\n\n\ndef test_campos_elf64_sym():\n    strtab = b"\\x00funcao\\x00objeto\\x00thread\\x00"\n\n    symtab = struct.pack(\n        "<IBBHQQ", 1, 0x12, 3, 0x1234,\n        0x123456789ABCDEF0, 0x100000020\n    )\n    symtab += struct.pack(\n        "<IBBHQQ", 8, 0x01, 0, 2, 0x2000, 32\n    )\n    symtab += struct.pack(\n        "<IBBHQQ", 15, 0x26, 0, 7, 0x3000, 64\n    )\n\n    assert ler(symtab, strtab) == [\n        {\n            "nome": "funcao",\n            "valor": 0x123456789ABCDEF0,\n            "tamanho": 0x100000020,\n            "bind": "GLOBAL",\n            "tipo": "FUNC",\n            "shndx": 0x1234,\n        },\n        {\n            "nome": "objeto",\n            "valor": 0x2000,\n            "tamanho": 32,\n            "bind": "LOCAL",\n            "tipo": "OBJECT",\n            "shndx": 2,\n        },\n        {\n            "nome": "thread",\n            "valor": 0x3000,\n            "tamanho": 64,\n            "bind": "WEAK",\n            "tipo": "TLS",\n            "shndx": 7,\n        },\n    ]\n\n\ndef test_simbolo_nulo_e_notype():\n    strtab = b"\\x00externo\\x00"\n    symtab = struct.pack("<IBBHQQ", 0, 0, 0, 0, 0, 0)\n    symtab += struct.pack("<IBBHQQ", 1, 0x10, 0, 0, 0, 0)\n\n    assert ler(symtab, strtab) == [\n        {\n            "nome": "", "valor": 0, "tamanho": 0,\n            "bind": "LOCAL", "tipo": "NOTYPE", "shndx": 0,\n        },\n        {\n            "nome": "externo", "valor": 0, "tamanho": 0,\n            "bind": "GLOBAL", "tipo": "NOTYPE", "shndx": 0,\n        },\n    ]\n    assert ler(b"", strtab) == []\n\n\ndef test_nome_cstring_por_offset():\n    strtab = b"\\x00prefixo_nome\\x00ignorar\\x00"\n    symtab = struct.pack("<IBBHQQ", 9, 0x12, 0, 1, 16, 8)\n\n    assert ler(symtab, strtab)[0]["nome"] == "nome"\n\n\ndef test_indice_nome_fora_da_strtab():\n    strtab = b"\\x00abc\\x00"\n    for indice in (len(strtab), len(strtab) + 100, 0xFFFFFFFF):\n        symtab = struct.pack(\n            "<IBBHQQ", indice, 0x12, 0, 1, 0, 0\n        )\n        with pytest.raises(ValueError):\n            ler(symtab, strtab)'
    _ns = {}
    exec(compile(_src, '<oraculo importado test_orc15_simbolos.py>', 'exec'), _ns)
    _f = _ns['test_campos_elf64_sym']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})
