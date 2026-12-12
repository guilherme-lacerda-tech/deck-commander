"""Oráculo: dc/acervo.py — catálogo do acervo autorizado; só usa entradas cuja transferência terminou. Não editar."""
import json
import os
import time

from dc import acervo


def _pkg(p):
    cab = bytearray(4096)
    cab[0:4] = bytes.fromhex("7F434E54")
    p.write_bytes(bytes(cab))


def test_entrada_estavel_e_identificada(tmp_path):
    jogo = tmp_path / "Jogo A"
    jogo.mkdir()
    _pkg(jogo / "a.pkg")
    estado = tmp_path / "estado.json"
    r1 = acervo.varrer([jogo], estado, agora=1000.0, estavel_s=60)
    assert r1[0]["estado"] == "transferindo"          # primeira vez: ainda sem histórico
    r2 = acervo.varrer([jogo], estado, agora=1100.0, estavel_s=60)
    e = r2[0]
    assert e["estado"] == "pronto" and e["caminho"] == str(jogo)
    assert e["arquivos"][0]["nome"] == "a.pkg" and "ps4_pkg" in e["arquivos"][0]["formatos"]
    assert e["bytes"] == 4096


def test_tamanho_mudou_volta_a_transferindo(tmp_path):
    jogo = tmp_path / "B"
    jogo.mkdir()
    (jogo / "x.bin").write_bytes(b"1" * 10)
    estado = tmp_path / "e.json"
    acervo.varrer([jogo], estado, agora=0.0, estavel_s=60)
    (jogo / "x.bin").write_bytes(b"1" * 20)
    assert acervo.varrer([jogo], estado, agora=100.0, estavel_s=60)[0]["estado"] == "transferindo"
    assert acervo.varrer([jogo], estado, agora=200.0, estavel_s=60)[0]["estado"] == "pronto"


def test_arquivo_parcial_impede_pronto(tmp_path):
    jogo = tmp_path / "C"
    jogo.mkdir()
    (jogo / "x.pkg.!qB").write_bytes(b"1")
    (jogo / "y.part").write_bytes(b"1")
    estado = tmp_path / "e.json"
    acervo.varrer([jogo], estado, agora=0.0, estavel_s=1)
    assert acervo.varrer([jogo], estado, agora=100.0, estavel_s=1)[0]["estado"] == "transferindo"


def test_caminho_ausente(tmp_path):
    r = acervo.varrer([tmp_path / "nao-existe"], tmp_path / "e.json", agora=0.0)
    assert r[0]["estado"] == "ausente"


def test_nao_le_arquivos_inteiros(tmp_path, monkeypatch):
    jogo = tmp_path / "D"
    jogo.mkdir()
    (jogo / "grande.bin").write_bytes(bytes(3_000_000))
    lidos = []
    import dc.receitas_formato as rf
    original = rf.identificar
    monkeypatch.setattr(rf, "identificar", lambda alvo, *a, **k: lidos.append(alvo) or original(alvo, *a, **k))
    acervo.varrer([jogo], tmp_path / "e.json", agora=0.0)
    assert lidos and all(not isinstance(x, (bytes, bytearray)) or len(x) <= 70_000 for x in lidos)


def test_estado_persistido_e_cli(tmp_path, capsys):
    jogo = tmp_path / "E"
    jogo.mkdir()
    (jogo / "a.txt").write_text("oi")
    estado = tmp_path / "e.json"
    acervo.varrer([jogo], estado, agora=0.0)
    assert str(jogo) in json.loads(estado.read_text(encoding="utf-8"))
    assert acervo.main(["--estado", str(estado), "--estavel-s", "0", str(jogo)]) == 0
    saida = json.loads(capsys.readouterr().out)
    assert saida[0]["caminho"] == str(jogo)
