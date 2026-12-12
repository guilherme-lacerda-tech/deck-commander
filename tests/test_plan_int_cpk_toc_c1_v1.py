import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.inspecionar_v2 import inspecionar_cpk
    tmp_path = __import__('pathlib').Path(__import__('tempfile').mkdtemp())
    cpk_file = tmp_path / 'teste.cpk'
    cpk_file.write_bytes(b'CPK \x00\x00\x00\x00')
    from unittest.mock import patch
    with patch('dc.cpk_toc.listar', return_value=[{'nome': 'sound/bgm.acb', 'offset': 1024, 'tamanho': 256, 'tamanho_extraido': 256}]) as mock_listar:
        resultado = inspecionar_cpk(cpk_file)
        mock_listar.assert_called_once_with(cpk_file)
        assert resultado['total_arquivos'] == 1
        assert resultado['arquivos'][0]['nome'] == 'sound/bgm.acb'
