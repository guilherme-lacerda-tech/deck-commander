import json
import pytest
import time
from pathlib import Path
from types import SimpleNamespace

from dc import empresa_gates as g
from dc import empresa_lab as lab

REPO = Path(__file__).resolve().parents[1]


def test_plano_com_simbolo_inventado_e_recusado_e_novo_explicito_aceito():
    idx = {"dc/a.py": ["f", "g"]}
    bom = {"passos": [{"arquivo": "dc/a.py", "simbolos": ["f"]}, {"arquivo": "dc/a.py", "simbolos": ["novo:h"]}, {"arquivo": "dc/a.py", "simbolos": ["g"]}]}
    assert g.avaliar_plano(bom, idx)["ok"]
    ruim = {"passos": bom["passos"][:2] + [{"arquivo": "dc/a.py", "simbolos": ["inexistente"]}]}
    assert not g.avaliar_plano(ruim, idx)["ok"]
    assert not g.avaliar_plano({"passos": [{"arquivo": "dc/zzz.py"}] * 3}, idx)["ok"]


def test_indice_de_simbolos_vem_do_codigo_real():
    idx = g.indice_simbolos(REPO)
    assert "executar" in idx["dc/empresa_worker.py"] and "repair" in idx["dc/empresa_lab.py"]


def test_caso_variante_e_inedito_e_coerente_com_o_contrato():
    cid = g.caso_variante("screen_g06", 1)
    base, novo = lab.CASES["screen_g06"], lab.CASES[cid]
    assert novo["names"] != base["names"] and sorted(novo["names"]) == sorted(base["names"])
    for v in novo["public"] + novo["private"]:
        d = dict(zip(novo["names"], v))
        assert novo["oracle"](*v) == base["oracle"](*[d[n] for n in base["names"]])
    assert lab.score(novo, novo["baseline"], "public")["failed"]


def test_qualificacao_classifica_os_122(tmp_path):
    r = g.qualificacao_122(tmp_path, time.monotonic())
    rel = json.loads(r["stdout"])
    assert rel["total"] == 122 and rel["contagem"]["SEM_PROVA"] == 122 and r["ok"]


def _lab(tmp, tid, result):
    d = tmp / "work" / lab.EVIDENCE_SUBDIR / tid / "1"; d.mkdir(parents=True)
    (d / "result.json").write_text(json.dumps(result), "utf-8")


def test_auditoria_recalcula_e_pega_artefato_adulterado(tmp_path):
    fila = {"tarefas": [{"id": i, "estado": "CONCLUIDA"} for i in ("EV-004", "EV-005", "EV-007", "EV-013", "EV-018", "EV-019")]}
    _lab(tmp_path, "EV-LAB-G06", {"passed": True, "case": "screen_g06", "artifact": "1 if requested and downloaded and launched else 0"})
    assert g.auditoria_final(tmp_path, fila, time.monotonic())["ok"]
    _lab(tmp_path, "EV-LAB-G19", {"passed": True, "case": "screen_g19", "artifact": "0"})
    assert not g.auditoria_final(tmp_path, fila, time.monotonic())["ok"]


def test_auditoria_e_certificacao_esperam_gates_e_dono(tmp_path):
    assert g.auditoria_final(tmp_path, {"tarefas": []}, time.monotonic())["blocked"]
    fila = {"tarefas": [{"id": i, "estado": "CONCLUIDA"} for i in g.GATE_IDS]}
    assert g.certificacao_final(tmp_path, fila, time.monotonic())["blocked"]
    (tmp_path / "config" / "empresa").mkdir(parents=True)
    (tmp_path / "config" / "empresa" / "aprovacao_dono.json").write_text('{"aprovado": true}', "utf-8")
    assert g.certificacao_final(tmp_path, fila, time.monotonic())["ok"]


def test_handoff_claude_confere_soma_e_lider(tmp_path):
    def falso(cmd, cwd, **kw):
        h = json.loads(Path(cwd, "handoff.json").read_text("utf-8"))
        res = {"total": sum(h["itens"]), "lider_anterior": h["lider_anterior"], "proximo_passo": "seguir"}
        return SimpleNamespace(stdout=json.dumps({"result": json.dumps(res)}), returncode=0)
    assert g.claude_handoff_real(tmp_path, time.monotonic(), executar=falso)["ok"]
    errado = lambda cmd, cwd, **kw: SimpleNamespace(stdout=json.dumps({"result": '{"total": 1}'}), returncode=0)
    assert not g.claude_handoff_real(tmp_path, time.monotonic(), executar=errado)["ok"]


def test_visual_cego_exige_acertar_os_controles(tmp_path):
    pytest.importorskip("PIL", reason="controle visual requer Pillow; executar no ambiente visual completo")
    casos = g.imagens_controle()
    gabarito = {b: d for b, d in casos}
    assert g.avaliacao_visual_independente(tmp_path, time.monotonic(), perguntar=lambda b: {"defeito": gabarito[b]})["ok"]
    assert not g.avaliacao_visual_independente(tmp_path, time.monotonic(), perguntar=lambda b: {"defeito": False})["ok"]


def test_bloqueios_classifica_com_sondas(tmp_path, monkeypatch):
    monkeypatch.setattr(g, "_sonda_ollama", lambda: {"ok": True})
    monkeypatch.setattr(g, "_sonda_claude", lambda: {"ok": True})
    monkeypatch.setattr(g, "_sonda_deck", lambda: {"ok": False})
    fila = {"tarefas": [{"id": "EV-025", "estado": "BLOQUEADA"}, {"id": "EV-021", "estado": "BLOQUEADA"}]}
    rel = json.loads(g.bloqueios_externos(tmp_path, fila, time.monotonic())["stdout"])
    tipos = {l["id"]: l["tipo"] for l in rel["classificacao"]}
    assert tipos == {"EV-025": "EXTERNO_INDISPONIVEL", "EV-021": "INTERNO"}


def test_deck_sem_host_fica_bloqueado(tmp_path, monkeypatch):
    monkeypatch.delenv("DC_DECK_HOST", raising=False)
    assert g.validacao_alvo_deck(tmp_path, time.monotonic())["blocked"]


def test_fragil_na_requalificacao_vira_nao_apto(tmp_path):
    _lab(tmp_path, "EV-LAB-B11", {"passed": True, "case": "screen_b11", "profile": "B11", "artifact": "0"})
    d = tmp_path / "work" / "empresa-gates" / "org_requalificacao"; d.mkdir(parents=True)
    (d / "1.json").write_text(json.dumps({"frageis": ["B11"]}), "utf-8")
    rel = json.loads(g.qualificacao_122(tmp_path, time.monotonic())["stdout"])
    linha = [p for p in rel["perfis"] if p["perfil"] == "B11"][0]
    assert linha["estado"] == "NAO_APTO_LAB" and "EV-013" in linha["motivo"]
