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


def test_franquia_em_ordem_de_lancamento(tmp_path, monkeypatch):
    monkeypatch.setattr(descobrir, "_baixar", _BAIXAR_REAL)
    p = get_paths(tmp_path).ensure()

    def abrir(req, timeout):
        u = req.full_url
        if "wbsearchentities" in u:
            return R(json.dumps({"search": [{"id": "Q390137"}]}).encode())
        if "UNION" in u:
            return R(json.dumps({"results": {"bindings": [{"c": {"value": "x/Q390137"}, "serie": {"value": "x/Q390137"}}]}}).encode())
        b = [{"nome": {"value": "God of War III"}, "ano": {"value": "2010"}, "plats": {"value": "PlayStation 3"}},
             {"nome": {"value": "God of War"}, "ano": {"value": "2005"}},
             {"nome": {"value": "God of War: Blade"}}]
        return R(json.dumps({"results": {"bindings": b}}).encode())
    qid, js = descobrir.franquia(p, "god of war", abrir=abrir)
    assert qid == "Q390137" and [j["nome"] for j in js] == ["God of War", "God of War III", "God of War: Blade"]


def test_versoes_com_nota_por_plataforma(tmp_path, monkeypatch):
    monkeypatch.setattr(descobrir, "_baixar", _BAIXAR_REAL)
    p = get_paths(tmp_path).ensure()

    def abrir(req, timeout):
        u = req.full_url
        if "wbsearchentities" in u:
            return R(json.dumps({"search": [{"id": "Q1"}]}).encode())
        if "VALUES" in u:
            return R(json.dumps({"results": {"bindings": [{"j": {"value": "x/Q1"}}]}}).encode())
        b = [{"pl": {"value": "x/Q10680"}}, {"pl": {"value": "x/Q182172"}}, {"pl": {"value": "x/Q999"}},
             {"n": {"value": "96"}, "pq": {"value": "x/Q182172"}}, {"n": {"value": "90"}}]
        return R(json.dumps({"results": {"bindings": b}}).encode())
    qid, vs = descobrir.versoes(p, "resident evil 4", abrir=abrir)
    assert vs == [{"console": "ps2", "nota": None, "nota_geral": 90}, {"console": "gc", "nota": 96, "nota_geral": None}]
