"""Fila nativa: reserva filtrada por recurso (slots PS4/Ollama/CPU do worker de IA)."""
from types import SimpleNamespace

from dc.native import fila


def test_reserva_por_recurso(tmp_path):
    paths = SimpleNamespace(state=tmp_path)
    a = fila.pedir(paths, "dc", "infra", "a", recurso_preferido="ps4")
    b = fila.pedir(paths, "dc", "infra", "b", recurso_preferido="ollama")
    assert fila.reservar(paths, "w1", recursos={"ollama"})["id"] == b["id"]
    assert fila.reservar(paths, "w2", recursos={"ollama"}) is None
    assert fila.reservar(paths, "w3", recursos={"ps4", "cpu"})["id"] == a["id"]
    assert fila.reservar(paths, "w4") is None
