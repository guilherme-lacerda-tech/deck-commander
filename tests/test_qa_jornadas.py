import json
from types import SimpleNamespace

from dc import qa_jornadas as Q


def test_falha_nova_vira_aviso_uma_vez_e_volta_avisa(tmp_path, monkeypatch):
    p = SimpleNamespace(state=tmp_path)
    estado = {"ok": False}
    def jornadas(paths):
        def f():
            assert estado["ok"], "quebrou"
        return [("iniciante", "busca", f)]
    monkeypatch.setattr(Q, "_jornadas", jornadas)
    avisos = []
    r = Q.rodar(p, avisos.append)
    assert r["falhas"] == 1 and "quebrou" in avisos[0]
    Q.rodar(p, avisos.append)
    assert len(avisos) == 1  # mesma falha não repete aviso
    estado["ok"] = True
    Q.rodar(p, avisos.append)
    assert "voltou a passar" in avisos[-1]
    assert len((tmp_path / "qa-jornadas.jsonl").read_text().splitlines()) == 3
    assert json.loads((tmp_path / "qa-jornadas.json").read_text())["ok"] == 1


def test_jornadas_cobrem_os_perfis_pedidos():
    perfis = {p for p, _, _ in Q._jornadas(SimpleNamespace(state=None))}
    assert {"iniciante", "avancado", "android", "deck", "web", "telegram", "regressao"} <= perfis
