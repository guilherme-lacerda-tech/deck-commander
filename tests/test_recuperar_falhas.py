import json
from types import SimpleNamespace

from dc.native import fila
from tools import recuperar_falhas as rf


def _falhar(paths, etapa, recurso="ps4", erro="E boom"):
    orc = {"tipo": "ia_codigo", "saida": "dc/x.py", "oraculo": "tests/test_x.py", "modelo": "ps4-9b"}
    t = fila.pedir(paths, "dc", "pacote", etapa, max_tentativas=1, recurso_preferido=recurso, orcamento=orc, prioridade=4)
    fila.reservar(paths, "w", lease_segundos=60, recursos={recurso})
    fila.falhar(paths, t["id"], "w", erro)
    return t


def test_cria_r2_herdando_erro_e_codigo_e_respeita_rotacao(tmp_path):
    paths = SimpleNamespace(state=tmp_path / "estado")
    slot = tmp_path / "slot_ps4"
    (slot / "dc").mkdir(parents=True)
    (slot / "dc" / "x.py").write_text("def f():\n    return 2\n")
    _falhar(paths, "M09-01-x")
    rel = rf.recuperar(tmp_path, {"ps4": slot}, fila)
    assert rel["criadas"] == ["M09-01-x-r2"]
    novo = [t for t in fila.listar(paths) if t["etapa"] == "M09-01-x-r2"][0]
    assert novo["recurso_preferido"] == "nuvem" and novo["orcamento"]["modelo"] == "nuvem:auto"
    assert novo["prioridade"] == 5 and "E boom" in novo["orcamento"]["herda_erro"]
    assert "return 2" in open(novo["orcamento"]["herda_codigo"]).read()
    assert rf.recuperar(tmp_path, {"ps4": slot}, fila)["criadas"] == []   # r2 viva: nada novo


def test_r3_vai_para_ollama_e_apos_r4_vai_para_revisao(tmp_path):
    paths = SimpleNamespace(state=tmp_path / "estado")
    _falhar(paths, "M09-02-y-r2", recurso="ollama")
    assert rf.recuperar(tmp_path, {}, fila)["criadas"] == ["M09-02-y-r3"]
    t3 = [t for t in fila.listar(paths) if t["etapa"] == "M09-02-y-r3"][0]
    assert t3["recurso_preferido"] == "ollama" and t3["orcamento"]["modelo"] == "ollama:qwen3-coder:30b"
    _falhar(paths, "M09-03-z-r4", recurso="ollama")
    rel = rf.recuperar(tmp_path, {}, fila)
    assert "M09-03-z" in rel["revisao"] and "M09-03-z-r5" not in rel["criadas"]
    assert "M09-03-z" in json.loads((tmp_path / "revisao_oraculo.json").read_text())
