"""Smart Performance (2.0 §12): regressão só com 2+ partidas de cada versão; texto com o que foi aprendido."""
import json

from dc import desempenho as D
from dc.paths import get_paths


def h(fps, emu):
    return {"fps_avg": fps, "fps_low": fps - 10, "emulador": emu, "minutos": 30, "at": "2026-11-28T10:00:00"}


def test_regressao_precisa_de_duas_partidas_de_cada_lado():
    assert D.regressao([h(60, "PCSX2:a"), h(58, "PCSX2:a"), h(40, "PCSX2:b")]) is None  # uma partida só: não é tendência
    r = D.regressao([h(60, "PCSX2:a"), h(58, "PCSX2:a"), h(40, "PCSX2:b"), h(42, "PCSX2:b")])
    assert "caiu de 59 para 41" in r and "/emulador voltar pcsx2" in r
    assert D.regressao([h(60, "PCSX2:a"), h(58, "PCSX2:a"), h(57, "PCSX2:b"), h(56, "PCSX2:b")]) is None


def test_versao_e_texto(tmp_path):
    p = get_paths(tmp_path).ensure()
    (p.data / "guardiao").mkdir()
    (p.data / "guardiao" / "estado.json").write_text(json.dumps({"PCSX2": {"versao": "31307c3e9fa0fda4"}}))
    assert D.versao_emulador(p, "ps2") == "PCSX2:31307c3e9fa0"
    (p.state / "perf").mkdir()
    (p.state / "perf" / "ps2-dmc3.json").write_text(json.dumps([h(55, "PCSX2:a") | {"watts_avg": 14.2, "verdict": "liso"}]))
    t = D.texto(p, "ps2-dmc3", "Devil May Cry 3", "ps2")
    assert "55 fps (pior 1%: 45) · 14.2 W · 30 min · liso" in t
    assert "Ainda sem partidas" in D.texto(p, "nada", "X", "ps2")
