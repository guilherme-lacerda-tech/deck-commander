from __future__ import annotations

import pytest

from dc.empresa_worker import _perfis_da_tarefa


def test_executor_resolves_participantes_com_perfis_distintos():
    profiles = _perfis_da_tarefa({"responsavel": "B02/G02"})
    assert [profile["id"] for profile in profiles] == ["B02", "G02"]
    assert profiles[0]["papel"] != profiles[1]["papel"]
    assert profiles[0]["permissoes"] != profiles[1]["permissoes"]


@pytest.mark.parametrize("responsavel", ["", "B02/ZZ99"])
def test_executor_recusa_agente_ausente_ou_desconhecido(responsavel):
    with pytest.raises(ValueError, match="participante"):
        _perfis_da_tarefa({"responsavel": responsavel})
