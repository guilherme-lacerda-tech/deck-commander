import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.acervo_carga_estatica import inventario_unityfs
    import struct
    tmp_path = __import__('pathlib').Path(__import__('tempfile').mkdtemp())
    info = bytes(16)
    info += struct.pack('>I', 1)
    info += struct.pack('>IIH', 128, 128, 0)
    info += struct.pack('>I', 2)
    info += struct.pack('>QQI', 0, 80, 0) + b'assets/textura_principal.png' + bytes([0])
    info += struct.pack('>QQI', 80, 48, 0) + b'assets/musica_tema.ogg' + bytes([0])
    prefixo = b'UnityFS' + bytes([0]) + struct.pack('>I', 6) + b'2022.3.0f1' + bytes([0]) + b'abc123' + bytes([0])
    header_len = len(prefixo) + 20
    header = prefixo + struct.pack('>QIII', header_len + len(info), len(info), len(info), 0)
    p = tmp_path / 'bundle.unity3d'
    p.write_bytes(header + info)
    r = inventario_unityfs(str(p))
    assert r['suportado'] is True
    assert r['versao'] == 6
    assert r['total_descomprimido'] == 128
    assert r['num_blocos'] == 1
    assert r['num_arquivos'] == 2
    assert [a['caminho'] for a in r['arquivos']] == ['assets/textura_principal.png', 'assets/musica_tema.ogg']
    assert [a['tamanho'] for a in r['arquivos']] == [80, 48]

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.acervo_carga_estatica import inventario_unityfs
    import struct
    tmp_path = __import__('pathlib').Path(__import__('tempfile').mkdtemp())
    prefixo = b'UnityFS' + bytes([0]) + struct.pack('>I', 6) + b'2022.3.0f1' + bytes([0]) + b'abc123' + bytes([0])
    header_len = len(prefixo) + 20
    header = prefixo + struct.pack('>QIII', header_len, 0, 0, 1)
    p = tmp_path / 'bundle_compactado.unity3d'
    p.write_bytes(header)
    r = inventario_unityfs(str(p))
    assert r['suportado'] is False
    assert r['compressao'] == 1
    assert r['total_descomprimido'] == 0
    assert r['num_blocos'] == 0
    assert r['num_arquivos'] == 0
    assert r['arquivos'] == []
