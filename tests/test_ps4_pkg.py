"""Oráculo: dc/ps4_pkg.py — tabela de entradas do PKG de PS4 (estrutura pública) e extração só do que NÃO é cifrado.

Layout (big-endian): cabeçalho magic 7F434E54; entry_count u32 em 0x10; table_offset u32 em 0x18.
Cada entrada 32 bytes: id u32, filename_offset u32, flags1 u32, flags2 u32, data_offset u32, data_size u32, 8 de padding.
flags1 bit 31 (0x80000000) = entrada cifrada. Nomes conhecidos por id: 0x1000 param.sfo, 0x1200 icon0.png,
0x1220 pic0.png, 0x1240 pic1.png, 0x1006 pronunciation.xml, 0x1007 pronunciation.sig, 0x1008 pic1.png? (não usar),
0x1001 playgo-chunk.dat, 0x1004 playgo-manifest.xml, 0x1005 pronunciation? (não usar), 0x0001 digests, 0x0010 entry_keys,
0x0020 image_key, 0x0080 general_digests, 0x0100 metas, 0x0200 entry_names, 0x0400 license.dat, 0x0401 license.info,
0x1260 changeinfo/changeinfo.xml. Desconhecido -> "entry_<id hex 4>".
"""
import struct

import pytest

from dc import ps4_pkg


def _pkg(entradas):
    """entradas: lista de (id, flags1, dados)."""
    tabela_off = 0x100
    dados_off = tabela_off + 32 * len(entradas)
    tabela, corpo = b"", b""
    for eid, flags1, dados in entradas:
        tabela += struct.pack(">IIIIII8x", eid, 0, flags1, 0, dados_off + len(corpo), len(dados))
        corpo += dados
    cab = bytearray(tabela_off)
    cab[0:4] = bytes.fromhex("7F434E54")
    struct.pack_into(">I", cab, 0x10, len(entradas))
    struct.pack_into(">I", cab, 0x18, tabela_off)
    return bytes(cab) + tabela + corpo


SFO = b"\x00PSF" + b"\x01\x01\x00\x00" + bytes(12)


def test_lista_entradas_com_nomes_e_cifragem(tmp_path):
    p = tmp_path / "a.pkg"
    p.write_bytes(_pkg([(0x1000, 0, SFO), (0x0400, 0x80000000, b"X" * 64), (0x1200, 0, b"\x89PNG" + bytes(12)),
                        (0x7777, 0, b"zz")]))
    es = ps4_pkg.listar(p)
    assert [e["nome"] for e in es] == ["param.sfo", "license.dat", "icon0.png", "entry_7777"]
    assert [e["cifrada"] for e in es] == [False, True, False, False]
    assert es[0]["tamanho"] == len(SFO) and es[0]["id"] == 0x1000
    assert es[1]["offset"] == es[0]["offset"] + len(SFO)


def test_extrai_somente_nao_cifradas_e_nunca_sobrescreve(tmp_path):
    p = tmp_path / "a.pkg"
    p.write_bytes(_pkg([(0x1000, 0, SFO), (0x0400, 0x80000000, b"X" * 64), (0x1200, 0, b"\x89PNG" + bytes(12))]))
    out = tmp_path / "saida"
    feitos = ps4_pkg.extrair(p, out, nomes=["param.sfo", "license.dat", "icon0.png"])
    assert sorted(feitos) == ["icon0.png", "param.sfo"]
    assert (out / "param.sfo").read_bytes() == SFO
    assert not (out / "license.dat").exists()
    with pytest.raises(FileExistsError):
        ps4_pkg.extrair(p, out, nomes=["param.sfo"])


def test_rejeita_nao_pkg_e_tabela_fora_do_arquivo(tmp_path):
    p = tmp_path / "x.pkg"
    p.write_bytes(b"lixo" * 100)
    with pytest.raises(ValueError):
        ps4_pkg.listar(p)
    ruim = bytearray(_pkg([(0x1000, 0, SFO)]))
    struct.pack_into(">I", ruim, 0x10, 10_000)  # contagem absurda: tabela passaria do fim
    p.write_bytes(bytes(ruim))
    with pytest.raises(ValueError):
        ps4_pkg.listar(p)


def test_entrada_com_dados_fora_do_arquivo_nao_e_extraida(tmp_path):
    raw = bytearray(_pkg([(0x1000, 0, SFO)]))
    struct.pack_into(">I", raw, 0x100 + 20, 10_000_000)  # data_size enorme
    p = tmp_path / "a.pkg"
    p.write_bytes(bytes(raw))
    with pytest.raises(ValueError):
        ps4_pkg.extrair(p, tmp_path / "o", nomes=["param.sfo"])


def test_le_so_o_necessario(tmp_path, monkeypatch):
    p = tmp_path / "grande.pkg"
    p.write_bytes(_pkg([(0x1000, 0, SFO)]) + bytes(5_000_000))
    lidos = []
    original = ps4_pkg._ler_trecho
    monkeypatch.setattr(ps4_pkg, "_ler_trecho", lambda f, off, n: lidos.append(n) or original(f, off, n))
    ps4_pkg.listar(p)
    assert sum(lidos) < 64 * 1024


def test_cli_lista_json(tmp_path, capsys):
    import json
    p = tmp_path / "a.pkg"
    p.write_bytes(_pkg([(0x1000, 0, SFO)]))
    assert ps4_pkg.main(["listar", str(p)]) == 0
    assert json.loads(capsys.readouterr().out)[0]["nome"] == "param.sfo"
