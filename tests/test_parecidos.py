"""Jogos parecidos (2.0 §9, melhoria 5): motivo vem do Wikidata; sigla vira nome; cache."""
import io
import json

from dc import descobrir
from dc.paths import get_paths

_BAIXAR_REAL = descobrir._baixar  # o conftest troca por um vazio; aqui a "internet" é o abrir falso abaixo


class R(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def abrir_falso(pedidos):
    def abrir(req, timeout):
        u = req.full_url
        pedidos.append(u)
        if "wbsearchentities" in u:
            assert "Devil+May+Cry+3" in u  # dmc3 virou o nome completo
            return R(json.dumps({"search": [{"id": "Q1"}, {"id": "Q839794"}]}).encode())
        if "VALUES" in json.dumps(u) or "VALUES" in u:
            return R(json.dumps({"results": {"bindings": [{"j": {"value": "http://www.wikidata.org/entity/Q839794"}}]}}).encode())
        b = [{"jogo": {"value": "x/Q2"}, "nome": {"value": "Bayonetta"}, "links": {"value": "60"}, "gc": {"value": "2"}},
             {"jogo": {"value": "x/Q3"}, "nome": {"value": "Devil May Cry 4"}, "links": {"value": "40"}, "gc": {"value": "3"},
              "serie": {"value": "1"}, "dev": {"value": "1"}}]
        return R(json.dumps({"results": {"bindings": b}}).encode())
    return abrir


def test_parecidos_com_motivo_e_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(descobrir, "_baixar", _BAIXAR_REAL)
    p = get_paths(tmp_path).ensure()
    ped = []
    qid, js = descobrir.parecidos(p, "dmc3", abrir=abrir_falso(ped))
    assert qid == "Q839794"
    assert js[0] == {"nome": "Devil May Cry 4", "motivo": "mesma franquia, mesmo estúdio, 3 gênero(s) em comum",
                     "pontos": js[0]["pontos"]}
    assert js[1]["nome"] == "Bayonetta" and js[1]["motivo"] == "2 gênero(s) em comum"
    n = len(ped)
    assert descobrir.parecidos(p, "dmc3", abrir=abrir_falso(ped))[1] == js and len(ped) == n  # do cache


def test_frase_parecido():
    from dc import universal
    assert universal.intencao("quero um jogo parecido com DMC3") == "/parecidos dmc3"
