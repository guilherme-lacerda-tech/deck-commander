from __future__ import annotations

import pytest

from dc import api
from dc.native import consulta
from dc.native.relatorio import gerar
from dc.paths import get_paths


@pytest.fixture
def paths(tmp_path):
    return get_paths(tmp_path).ensure()


def test_rota_native_exige_mesma_autorizacao_do_play(paths):
    codigo, corpo = api.rotear(paths, "GET", "/v1/play/native?titulo=God%20of%20War", None, None)
    assert codigo == 401 and corpo["erro"] == "não autenticado"
    codigo, corpo = api.rotear(paths, "GET", "/v1/play/native?titulo=God%20of%20War", None, "deck")
    assert codigo == 200 and {p["id"] for p in corpo["projetos"]} == {"gow-ps2-comunidade", "gow-ps2-automatico"}
    assert all(p["estado"] != "CERTIFICADO" and not p["pode_jogar"] for p in corpo["projetos"])


def test_evidencias_dos_pilotos_e_comparacao_estatica(paths):
    soh = consulta.por_titulo(paths, "Zelda: Ocarina of Time")["projetos"][0]
    assert any("11 min 43 s" in e["texto"] for e in soh["etapas_comprovadas"])
    assert soh["comparacao"] and "não é benchmark" in soh["comparacao"]["texto"]
    gow = consulta.por_titulo(paths, "God of War")["projetos"]
    comunidade = next(p for p in gow if p["id"] == "gow-ps2-comunidade")
    assert any("32 min" in e["texto"] for e in comunidade["etapas_comprovadas"])
    assert any("permissão automática" in e["texto"] for e in comunidade["bloqueios"])


def test_relatorio_usa_dados_persistentes(paths, tmp_path):
    destino = gerar(paths, tmp_path / "STATUS.md")
    texto = destino.read_text("utf-8")
    assert "11 min 43 s" in texto and "SCUS_973.99" in texto
    assert "Estado: `CERTIFICADO`" not in texto
