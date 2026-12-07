"""Oráculo: dc/catalogo_texturas.py — catálogo de texturas/imagens de uma pasta (PNG, DDS, KTX2, PVR3), só leitura.

Usa as receitas de dc.receitas_formato (ids png_ihdr, dds, ktx2, pvr3). Não editar para passar.
"""
import json
import struct
import zlib

from dc import catalogo_texturas as ct


def _png(w, h):
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    chunk = struct.pack(">I", 13) + b"IHDR" + ihdr + struct.pack(">I", zlib.crc32(b"IHDR" + ihdr))
    return b"\x89PNG\r\n\x1a\n" + chunk + bytes(16)


def _dds(w, h, mips=1):
    cab = bytearray(128)
    cab[0:4] = b"DDS "
    struct.pack_into("<I", cab, 4, 124)
    struct.pack_into("<I", cab, 12, h)
    struct.pack_into("<I", cab, 16, w)
    struct.pack_into("<I", cab, 28, mips)
    struct.pack_into("<4s", cab, 84, b"DXT1")
    return bytes(cab) + bytes(w * h // 2)


def test_cataloga_por_formato_e_dimensao(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "x.png").write_bytes(_png(64, 32))
    (tmp_path / "b.dds").write_bytes(_dds(256, 128))
    (tmp_path / "nada.txt").write_text("oi")
    c = ct.catalogar(tmp_path)
    por = {i["caminho"]: i for i in c["itens"]}
    assert set(por) == {"a/x.png", "b.dds"}
    assert por["a/x.png"]["formato"] == "png_ihdr" and (por["a/x.png"]["largura"], por["a/x.png"]["altura"]) == (64, 32)
    assert por["b.dds"]["formato"] == "dds" and (por["b.dds"]["largura"], por["b.dds"]["altura"]) == (256, 128)
    assert c["resumo"]["por_formato"] == {"dds": 1, "png_ihdr": 1}
    assert c["resumo"]["ignorados"] == 1


def test_deduplica_por_conteudo(tmp_path):
    (tmp_path / "1.png").write_bytes(_png(16, 16))
    (tmp_path / "2.png").write_bytes(_png(16, 16))
    (tmp_path / "3.png").write_bytes(_png(32, 16))
    c = ct.catalogar(tmp_path)
    grupos = c["duplicados"]
    assert grupos == [["1.png", "2.png"]]
    assert c["resumo"]["unicos"] == 2


def test_potencia_de_dois_e_maior_lado(tmp_path):
    (tmp_path / "np2.png").write_bytes(_png(100, 64))
    (tmp_path / "p2.dds").write_bytes(_dds(512, 512))
    por = {i["caminho"]: i for i in ct.catalogar(tmp_path)["itens"]}
    assert por["np2.png"]["potencia_de_2"] is False and por["p2.dds"]["potencia_de_2"] is True
    assert por["p2.dds"]["maior_lado"] == 512


def test_nao_le_arquivo_inteiro_para_identificar(tmp_path, monkeypatch):
    (tmp_path / "g.dds").write_bytes(_dds(1024, 1024))  # ~512 KB
    import dc.receitas_formato as rf
    vistos = []
    orig = rf.identificar
    monkeypatch.setattr(rf, "identificar", lambda alvo, *a, **k: vistos.append(alvo) or orig(alvo, *a, **k))
    ct.catalogar(tmp_path)
    assert vistos and all(not isinstance(v, (bytes, bytearray)) or len(v) <= 70_000 for v in vistos)


def test_pasta_inexistente(tmp_path):
    import pytest
    with pytest.raises(ValueError):
        ct.catalogar(tmp_path / "nao")


def test_cli_json(tmp_path, capsys):
    (tmp_path / "x.png").write_bytes(_png(8, 8))
    assert ct.main([str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out)["resumo"]["por_formato"] == {"png_ihdr": 1}
