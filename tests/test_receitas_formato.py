"""Oráculo (T01/T02): reconhecimento de formato por receitas declarativas (20 receitas do ChatGPT)."""
import json
import struct

import pytest

from dc import receitas_formato as rf


def test_carrega_12_leitores_e_8_calculos():
    rs = rf.carregar()
    ids = [r["id"] for r in rs]
    baseline = json.loads((rf.PASTA_PADRAO / "MANIFESTO_BASELINE.json").read_text(encoding="utf-8"))
    originais = {r["id"] for r in baseline["receitas"] if r["id"] not in rf.CALCULOS}
    assert len(originais) == 12 and originais <= set(ids)
    assert ids == sorted(set(ids))
    assert set(rf.carregar_calculos()) == set(rf.CALCULOS)
    assert {"xex2", "ines", "gba", "nds", "dds", "ktx2", "glb", "wav", "n64_z64", "megadrive"} <= set(ids)


def test_xex2_le_campos_big_endian():
    cab = b"XEX2" + struct.pack(">IIIII", 1, 0x2000, 0, 0x3000, 7) + bytes(40)
    res = {r["id"]: r["campos"] for r in rf.identificar(cab)}
    assert "xex2" in res
    assert res["xex2"]["pe_offset"] == 0x2000 and res["xex2"]["optional_header_count"] == 7
    assert res["xex2"]["table_offset"] == 24 and res["xex2"]["table_bytes"] == 56 and res["xex2"]["table_end"] == 80


def test_ines_por_arquivo(tmp_path):
    p = tmp_path / "jogo.nes"
    p.write_bytes(b"NES\x1a" + bytes([2, 1, 0, 0]) + bytes(8) + bytes(5000))
    ines = {r["id"]: r["campos"] for r in rf.identificar(p)}["ines"]
    assert ines["prg_offset"] == 16 and ines["prg_bytes"] == 32768 and ines["chr_bytes"] == 8192
    assert "ines" in [r["id"] for r in rf.identificar(str(p))]


def test_arquivo_desconhecido_e_curto_nao_casam(tmp_path):
    assert rf.identificar(b"lixo" * 100) == []
    assert rf.identificar(b"XEX") == []


def test_le_so_o_comeco(tmp_path):
    p = tmp_path / "grande.bin"
    p.write_bytes(b"XEX2" + bytes(60) + bytes(10_000_000))
    assert [r["id"] for r in rf.identificar(p, max_bytes=64)] == ["xex2"]


@pytest.mark.parametrize("ruim", [
    {"id": "x", "minimum": 4, "signatures": [], "fields": [{"name": "a", "offset": 0, "length": 1, "encoding": "ascii"}]},
    {"id": "x", "minimum": 4, "signatures": [{"offset": 2, "hex": "aabbcc"}], "fields": [{"name": "a", "offset": 0, "length": 1, "encoding": "ascii"}]},
    {"id": "x", "minimum": 4, "signatures": [{"offset": 0, "hex": "aa"}], "fields": [{"name": "a", "offset": 0, "length": 9, "encoding": "uintle"}]},
    {"id": "X!", "minimum": 4, "signatures": [{"offset": 0, "hex": "aa"}], "fields": [{"name": "a", "offset": 0, "length": 1, "encoding": "ascii"}]},
    {"id": "x", "minimum": 4, "signatures": [{"offset": 0, "hex": "aa"}], "fields": [{"name": "a", "offset": 0, "length": 1, "encoding": "ascii"}], "extra": 1},
])
def test_rejeita_receitas_malformadas(ruim):
    with pytest.raises(ValueError):
        rf.validar(ruim)


def test_ids_duplicados_rejeitados(tmp_path):
    r = {"id": "a", "minimum": 4, "signatures": [{"offset": 0, "hex": "aa"}], "fields": [{"name": "a", "offset": 0, "length": 1, "encoding": "ascii"}]}
    (tmp_path / "a.json").write_text(json.dumps(r))
    (tmp_path / "b.json").write_text(json.dumps(r))
    with pytest.raises(ValueError):
        rf.carregar(tmp_path)


def test_cli(tmp_path, capsys):
    p = tmp_path / "a.gba"
    p.write_bytes(bytes(0xA0) + b"POKEMON FIRE" + b"BPRE01" + bytes(200))
    assert rf.main([str(p)]) == 0
    saida = json.loads(capsys.readouterr().out)
    assert str(p) in saida
