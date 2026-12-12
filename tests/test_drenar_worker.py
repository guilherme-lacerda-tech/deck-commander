from types import SimpleNamespace

from dc.native import fila
from tools import drenar_e_reiniciar_worker as dr


def test_drena_espera_mata_e_retoma(tmp_path):
    paths = SimpleNamespace(state=tmp_path / "estado")
    a = fila.pedir(paths, "dc", "p", "A")
    fila.pedir(paths, "dc", "p", "B")
    fila.reservar(paths, "w", lease_segundos=60)  # A em execução
    eventos = []

    def dormir(s):
        eventos.append("dormiu")
        assert {t["etapa"]: t["estado"] for t in fila.listar(paths)}["B"] == "PAUSADA"
        fila.concluir(paths, a["id"], "w")

    r = dr.drenar(tmp_path, fila, matar=lambda: eventos.append("matou") or True,
                  relancar=lambda: eventos.append("relancou"), dormir=dormir)
    assert r == {"ocioso": True, "worker_encerrado": True, "retomadas": 1}
    assert eventos == ["dormiu", "matou", "relancou"]
    assert {t["etapa"]: t["estado"] for t in fila.listar(paths)} == {"A": "CONCLUIDA", "B": "PENDENTE"}


def test_limite_estourado_nao_mata_e_retoma(tmp_path):
    paths = SimpleNamespace(state=tmp_path / "estado")
    fila.pedir(paths, "dc", "p", "A")
    fila.pedir(paths, "dc", "p", "B")
    fila.reservar(paths, "w", lease_segundos=60)
    t = iter(range(0, 1000, 10))
    r = dr.drenar(tmp_path, fila, matar=lambda: 1 / 0, relancar=lambda: 1 / 0,
                  max_espera_s=30, dormir=lambda s: None, agora=lambda: next(t))
    assert r["ocioso"] is False and r["worker_encerrado"] is False
    assert {x["etapa"]: x["estado"] for x in fila.listar(paths)}["B"] == "PENDENTE"
