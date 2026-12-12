import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.acervo_ps import inventario_psarc
    import struct
    tmp_path = __import__('pathlib').Path(__import__('tempfile').mkdtemp())
    nomes = ['capa.dds', 'tema.wav']
    tamanhos = [1234, 5678]
    nomes_bytes = b'\n'.join(n.encode() for n in nomes)
    offset_dados = 32 + len(nomes) * 30 + 2
    data_start = offset_dados + len(nomes_bytes)
    offsets = [data_start, data_start + tamanhos[0]]
    entradas = b''.join(struct.pack('>16sI5s5s', b'\x00' * 16, i, tamanhos[i].to_bytes(5, 'big'), offsets[i].to_bytes(5, 'big')) for i in range(len(nomes)))
    cabecalho = struct.pack('>4sI4sIIIII', b'PSAR', 0x10004, b'lzma', offset_dados, 30, len(nomes), sum(tamanhos), 0)
    conteudo = cabecalho + entradas + struct.pack('<H', len(nomes_bytes)) + nomes_bytes + b'A' * tamanhos[0] + b'B' * tamanhos[1]
    arquivo = tmp_path / 'jogo.psarc'
    arquivo.write_bytes(conteudo)
    resultado = inventario_psarc(arquivo)
    assert [(m['nome'], m['tamanho']) for m in resultado] == [('capa.dds', 1234), ('tema.wav', 5678)]
