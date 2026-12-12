"""Oráculo: dc/native/trava_unica.py — impede dois workers persistentes ao mesmo tempo. Não editar para passar."""
import json
import os

from dc.native.trava_unica import TravaUnica, processo_vivo


def test_adquire_uma_vez_e_libera(tmp_path):
    p = tmp_path / "worker.lock"
    a, b = TravaUnica(p), TravaUnica(p)
    assert a.adquirir() is True
    assert json.loads(p.read_text())["pid"] == os.getpid()
    assert b.adquirir() is False          # mesmo pid vivo: segunda instância recusada
    a.liberar()
    assert not p.exists()
    assert b.adquirir() is True
    b.liberar()


def test_trava_de_processo_morto_e_assumida(tmp_path):
    p = tmp_path / "worker.lock"
    p.write_text(json.dumps({"pid": 999999, "desde": 0}))
    assert processo_vivo(999999) is False
    t = TravaUnica(p)
    assert t.adquirir() is True
    assert json.loads(p.read_text())["pid"] == os.getpid()
    t.liberar()


def test_trava_corrompida_e_assumida(tmp_path):
    p = tmp_path / "worker.lock"
    p.write_text("lixo")
    t = TravaUnica(p)
    assert t.adquirir() is True
    t.liberar()


def test_processo_atual_vivo_e_context_manager(tmp_path):
    assert processo_vivo(os.getpid()) is True
    with TravaUnica(tmp_path / "x.lock") as ok:
        assert ok is True
        assert (tmp_path / "x.lock").exists()
    assert not (tmp_path / "x.lock").exists()
