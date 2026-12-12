import json
import subprocess
from types import SimpleNamespace

from dc.native import necessidades as N, projetos, status_deck


def test_ponte_sanitiza_e_necessidade_de_qa(tmp_path):
    bruto = json.dumps({"em": 1.0, "ok": 8, "falhas": 1, "jornadas": [
        {"perfil": "android", "jornada": "capa do jogo carrega como imagem", "ok": False,
         "erro": "capa 404 em http://10.9.8.7:8766 /home/deck/x token abcdefghijklmnopqrstuvwxyz0123456789",
         "modulos": ["dc/play.py", "dc/vitrine.py"]},
        {"perfil": "deck", "jornada": "início do Play", "ok": True}]}).encode()
    limpo = status_deck.puxar_qa(tmp_path, bruto)
    erro = limpo["jornadas"][0]["erro"]
    assert "10.9.8.7" not in erro and "/home/deck" not in erro and "abcdefghij" not in erro
    repo = tmp_path / "repo"
    (repo / "dc").mkdir(parents=True)
    (repo / "dc" / "play.py").write_text("def imagem():\n    return None\n")
    nec = [n for n in N.coletar(tmp_path, repo, []) if n["tipo"] == "qa"]
    assert len(nec) == 1 and nec[0]["modulos"] == ["dc/play.py"] and nec[0]["id"].startswith("QA-CAPA")
    assert "Evidência (sanitizada)" in N.prompt_qa(repo, nec[0])


def test_validar_qa_exige_reproduzir_a_falha(tmp_path):
    repo = tmp_path
    (repo / "dc").mkdir()
    (repo / "tests").mkdir()
    (repo / "dc" / "play.py").write_text("def imagem():\n    return None\n")
    n = {"id": "QA-CAPA", "jornada": "capa", "modulos": ["dc/play.py"]}
    prop = {"modulo": "dc/play.py", "funcao": "imagem", "criterios": ["capa existe"], "ancoras": ["assert imagem() is not None"]}
    vermelho = lambda r, t, s: SimpleNamespace(returncode=1, stdout="FAILED test_ancora_c1", stderr="")
    verde = lambda r, t, s: SimpleNamespace(returncode=0, stdout="", stderr="")
    obj = N.validar_qa(tmp_path, repo, n, prop, vermelho)
    assert obj["origem"]["tipo"] == "qa" and obj["frente"] == "dc-produto"
    import pytest
    with pytest.raises(ValueError, match="não reproduzem"):
        N.validar_qa(tmp_path, repo, n, prop, verde)
    with pytest.raises(ValueError, match="fora da jornada"):
        N.validar_qa(tmp_path, repo, n, {**prop, "modulo": "dc/outro.py"}, vermelho)


def test_painel_separa_empresas(tmp_path):
    from dc.native import fila
    st = SimpleNamespace(state=tmp_path / "estado")
    fila.pedir(st, "dc", "x", "A", frente="dc-traducao")
    fila.pedir(st, "gl", "roblox", "B", frente="gl-roblox")
    p = projetos.painel(tmp_path)
    assert p["empresas"]["deck-commander"]["frentes"]["dc-traducao"]["fila"] == 1
    assert p["empresas"]["gl-games"]["frentes"]["gl-roblox"]["fila"] == 1
    assert p["empresas"]["gl-games"]["situacao"].startswith("com fila")
