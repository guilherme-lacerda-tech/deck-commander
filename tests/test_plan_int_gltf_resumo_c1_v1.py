import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.acervo_carga_estatica import inventario_gltf
    import json
    tmp_path = __import__('pathlib').Path(__import__('tempfile').mkdtemp())
    p = tmp_path / 'modelo.gltf'
    p.write_text(json.dumps({'asset': {'version': '2.0'}, 'meshes': [{}, {}], 'materials': [{}], 'textures': [{}, {}], 'buffers': [{'byteLength': 100, 'uri': 'a.bin'}, {'byteLength': 50, 'uri': 'b.bin'}]}), encoding='utf-8')
    r = inventario_gltf(str(p))
    assert r['formato'] == 'gltf'
    assert r['malhas'] == 2
    assert r['materiais'] == 1
    assert r['texturas'] == 2
    assert r['buffers'] == [100, 50]
    assert r['total_bytes_buffers'] == 150
