import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from dc.native import fila, planejador_aberto as pa

OBJ = {"schema": "dc.objetivos.v1", "pesos": {"ps4": 60, "ps3": 25, "ps2": 10, "outros": 5}, "objetivos": [
    {"id": "PS4-X", "plataforma": "ps4", "marco": 2, "modulo": "dc/ps4/x.py", "contexto": [],
     "descricao": "soma", "criterios": ["soma(a,b)", "soma rejeita str"]},
    {"id": "PS3-Y", "plataforma": "ps3", "marco": 3, "modulo": "dc/ps3/y.py", "contexto": [],
     "descricao": "dobro", "criterios": ["dobro(x)"]},
]}

TESTE_BOM = '''import pytest
from dc.ps4.x import soma

def test_soma():
    assert soma(1, 2) == 3
    assert soma(0, 0) == 0

def test_tipo():
    with pytest.raises(TypeError):
        soma("a", 1)
'''


@pytest.fixture
def amb(tmp_path, monkeypatch):
    repo = tmp_path / "repo"; (repo / "dc").mkdir(parents=True)
    obj = repo / "specs" / "objetivos_produto.json"; obj.parent.mkdir()
    obj.write_text(json.dumps(OBJ), encoding="utf-8")
    slots = {"ollama": tmp_path / "s1", "ps4": tmp_path / "s2"}
    for s in slots.values():
        (s / "dc").mkdir(parents=True)
    base = tmp_path / "base"; base.mkdir()
    monkeypatch.setattr(pa, "OBJETIVOS", obj)
    monkeypatch.setattr(pa, "REPO", repo)
    monkeypatch.setattr(pa, "_commit", lambda *a, **k: None)
    return SimpleNamespace(repo=repo, slots=slots, base=base, paths=SimpleNamespace(state=base / "estado"))


def resposta(teste=TESTE_BOM):
    return lambda modelo, prompt, **k: {"texto": f"```spec\nImplemente soma(a, b) que devolve a soma de inteiros e rejeita tipos inválidos com TypeError.\n```\n```python\n{teste}```", "modelo": modelo}


def vermelho(rc=1):
    return lambda repo, teste, timeout: subprocess.CompletedProcess([], rc, "1 failed", "")


def test_planeja_ps4_primeiro_com_planejador_independente(amb):
    ev = pa.planejar_um(amb.base, amb.slots, chamar=resposta(), oraculo=vermelho())
    assert ev["tipo"] == "plano_enfileirado" and ev["etapa"] == "PLAN-PS4-X-C1"
    assert ev["implementador"] in amb.slots and ev["independente"] is True  # slot escolhido pelo roteador (medição)
    t = fila.listar(amb.paths)[0]
    assert t["orcamento"]["saida"] == "dc/ps4/x.py" and t["recurso_preferido"] == ev["implementador"]
    for d in (amb.repo, *amb.slots.values()):
        assert (d / t["orcamento"]["oraculo"]).read_text(encoding="utf-8") == TESTE_BOM


def test_fila_com_trabalho_nao_infla(amb):
    ev1 = pa.planejar_um(amb.base, amb.slots, chamar=resposta(), oraculo=vermelho())
    # critério 1 em andamento: não pula para o critério 2 do mesmo objetivo; vai para PS3
    ev2 = pa.planejar_um(amb.base, amb.slots, chamar=resposta(TESTE_BOM.replace("dc.ps4.x", "dc.ps3.y")),
                         oraculo=vermelho())
    assert ev2["etapa"] == "PLAN-PS3-Y-C1" and ev2["implementador"] != ev1["implementador"]  # só o slot livre recebe
    assert pa.planejar_um(amb.base, amb.slots, chamar=resposta(), oraculo=vermelho()) is None


def test_teste_verde_ou_inseguro_e_recusado(amb):
    ev = pa.planejar_um(amb.base, amb.slots, chamar=resposta(), oraculo=vermelho(0))
    assert ev["tipo"] == "plano_recusado" and "já passa" in ev["motivo"]
    ev = pa.planejar_um(amb.base, amb.slots, chamar=resposta("import os\n" + TESTE_BOM), oraculo=vermelho())
    assert ev["tipo"] == "plano_recusado" and "import proibido" in ev["motivo"]
    assert fila.listar(amb.paths) == []


def test_recusa_vira_contexto_do_proximo_plano(amb):
    pa.planejar_um(amb.base, amb.slots, chamar=resposta("x = 1\n"), oraculo=vermelho())
    vistos = []
    def chamar(modelo, prompt, **k):
        vistos.append(prompt); return resposta()(modelo, prompt)
    pa.planejar_um(amb.base, amb.slots, chamar=chamar, oraculo=vermelho())
    assert "PLANO ANTERIOR RECUSADO" in vistos[0]


def test_criterio_esgotado_replaneja_e_depois_bloqueia_sem_parar_plataforma(amb):
    def esgota():
        rows = fila.listar(amb.paths)
        t = next(r for r in rows if r["estado"] == fila.PENDENTE and r["etapa"].startswith("PLAN-PS4-X"))
        fila.reservar(amb.paths, "w", recursos={t["recurso_preferido"]})
        fila.falhar(amb.paths, t["id"], "w", "erro");
        rows = fila.listar(amb.paths)
        rev = amb.base / "revisao_oraculo.json"
        r = json.loads(rev.read_text(encoding="utf-8")) if rev.exists() else {}
        for x in rows:
            if x["estado"] == fila.FALHOU:
                r[pa._sem_r(x["etapa"])] = {"erro": "assert 4 == 3"}
        rev.write_text(json.dumps(r), encoding="utf-8")
    so_ps4 = dict(OBJ, objetivos=OBJ["objetivos"][:1])
    pa.OBJETIVOS.write_text(json.dumps(so_ps4), encoding="utf-8")
    # força falha definitiva da 1ª versão (max_tentativas esgotadas)
    pa.planejar_um(amb.base, {"ps4": amb.slots["ps4"]}, chamar=resposta(), oraculo=vermelho())
    for _ in range(3):
        esgota() if any(r["estado"] == fila.PENDENTE for r in fila.listar(amb.paths)) else None
    sit = pa.situacao(amb.base)
    assert sit["PLAN-PS4-X-C1"]["estado"] == "replanejar"
    ev = pa.planejar_um(amb.base, {"ps4": amb.slots["ps4"]},
                        chamar=resposta(TESTE_BOM.replace("0, 0) == 0", "5, 5) == 10")), oraculo=vermelho())
    assert ev["versao"] == "PLAN-PS4-X-C1-v2"
    for _ in range(3):
        esgota() if any(r["estado"] == fila.PENDENTE for r in fila.listar(amb.paths)) else None
    assert pa.situacao(amb.base)["PLAN-PS4-X-C1"]["estado"] == "bloqueado"
    # a plataforma continua: o próximo plano vai para outro objetivo
    pa.OBJETIVOS.write_text(json.dumps(OBJ), encoding="utf-8")
    ev = pa.planejar_um(amb.base, {"ps4": amb.slots["ps4"]},
                        chamar=resposta(TESTE_BOM.replace("dc.ps4.x import soma", "dc.ps3.y import soma")),
                        oraculo=vermelho())
    assert ev["tipo"] == "plano_enfileirado" and ev["etapa"] == "PLAN-PS3-Y-C1"


def test_sem_trabalho_registra_impedimento_uma_vez(amb, monkeypatch):
    monkeypatch.setattr(pa, "escolher", lambda base, rows: None)
    for _ in range(3):
        assert pa.planejar_um(amb.base, amb.slots, chamar=resposta(), oraculo=vermelho())["tipo"] == "sem_trabalho_viavel"
    linhas = (amb.base / "planejamento" / "planejamento.jsonl").read_text(encoding="utf-8").splitlines()
    linhas = [l for l in linhas if "sem_trabalho_viavel" in l]  # antes, o gerador de necessidades registra a busca
    assert len(linhas) == 1


def test_ancoras_entram_no_prompt_e_no_oraculo_congelado(amb):
    obj = json.loads(pa.OBJETIVOS.read_text(encoding="utf-8"))
    obj["objetivos"][0].update(funcao="soma", ancoras=["assert soma(2, 3) == 5", "with pytest.raises(TypeError):\n    soma('a', 1)"])
    pa.OBJETIVOS.write_text(json.dumps(obj), encoding="utf-8")
    vistos = []
    def chamar(modelo, prompt, **k):
        vistos.append(prompt); return resposta()(modelo, prompt)
    ev = pa.planejar_um(amb.base, amb.slots, chamar=chamar, oraculo=vermelho())
    assert ev["tipo"] == "plano_enfileirado" and "ASSERÇÕES-ÂNCORA" in vistos[0]
    t = fila.listar(amb.paths)[0]
    congelado = (amb.repo / t["orcamento"]["oraculo"]).read_text(encoding="utf-8")
    assert "def test_ancora_c1():" in congelado and "soma(2, 3) == 5" in congelado
    assert "test_ancora_c2" not in congelado  # só critérios 1..k
    ev = pa.planejar_um(amb.base, amb.slots, chamar=resposta(TESTE_BOM + "\ndef test_ancora_c9():\n    assert True\n"),
                        oraculo=vermelho())
    assert ev["tipo"] == "plano_recusado"


def test_cancelada_nao_prende_criterio_e_nova_versao_e_criada(amb):
    ev = pa.planejar_um(amb.base, amb.slots, chamar=resposta(), oraculo=vermelho())
    fila.cancelar(amb.paths, ev["tarefa"])
    assert pa.situacao(amb.base)["PLAN-PS4-X-C1"]["estado"] == "pendente"
    ev = pa.planejar_um(amb.base, amb.slots, chamar=resposta(TESTE_BOM.replace("0, 0) == 0", "1, 1) == 2")),
                        oraculo=vermelho())
    assert ev["versao"] == "PLAN-PS4-X-C1-v2"


def _com_ancoras(amb):
    obj = json.loads(pa.OBJETIVOS.read_text(encoding="utf-8"))
    obj["objetivos"][0].update(funcao="soma", ancoras=["assert soma(2, 3) == 5", "with pytest.raises(TypeError):\n    soma('a', 1)"])
    pa.OBJETIVOS.write_text(json.dumps(obj), encoding="utf-8")


def test_com_ancoras_oraculo_e_so_ancoras_e_teste_do_modelo_vira_proposta(amb):
    _com_ancoras(amb)
    ev = pa.planejar_um(amb.base, amb.slots, chamar=resposta(TESTE_BOM.replace("== 3", "== 999")), oraculo=vermelho())
    t = fila.listar(amb.paths)[0]
    congelado = (amb.repo / t["orcamento"]["oraculo"]).read_text(encoding="utf-8")
    assert "999" not in congelado and "def test_ancora_c1" in congelado
    assert (amb.base / "planejamento" / "propostas").is_dir() and ev["tipo"] == "plano_enfileirado"


def test_criterio_ja_atendido_nao_gasta_inferencia(amb):
    _com_ancoras(amb)
    chamadas = []
    ev = pa.planejar_um(amb.base, amb.slots, chamar=lambda *a, **k: chamadas.append(1), oraculo=vermelho(0))
    assert ev["tipo"] == "criterio_ja_atendido" and chamadas == []
    assert pa.situacao(amb.base)["PLAN-PS4-X-C1"]["estado"] == "concluido"
    assert pa.escolher(amb.base, [])[2] != "PLAN-PS4-X-C1"  # não repete critério concluído


def test_sobras_no_slot_nao_contam_como_criterio_atendido(amb):
    _com_ancoras(amb)
    vistos = []
    def oraculo(repo, teste, timeout):
        vistos.append(Path(repo)); return subprocess.CompletedProcess([], 1, "1 failed", "")
    pa.planejar_um(amb.base, amb.slots, chamar=resposta(), oraculo=oraculo)
    assert vistos and vistos[0] == amb.repo  # checagem vermelha contra o código publicado
