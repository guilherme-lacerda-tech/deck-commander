import subprocess
from pathlib import Path
from types import SimpleNamespace

from dc.native import fila
from tools import publicar_aprovados as pub

SUITE_OK = lambda r: {"completo": True, "falhas": [], "resumo": "1 passed"}


def _git(cwd, *a):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True)


def _repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "t")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_a.py").write_text("def test_a():\n    pass\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    slot = tmp_path / "slot"
    _git(repo, "worktree", "add", "-q", "--detach", str(slot))
    return repo, slot


def _pedir(paths, etapa, saida, depende=None, deps_ids=None):
    orc = {"tipo": "ia_codigo", "saida": saida, "oraculo": "tests/test_a.py", "modelo": "m"}
    if depende:
        orc["depende"] = depende
    return fila.pedir(paths, "dc", "pacote", etapa, orcamento=orc, dependencias=deps_ids)


def _concluir(paths, t, base, saida, texto):
    r = fila.reservar(paths, "w", lease_segundos=60)
    assert r["id"] == t["id"]
    fila.concluir(paths, t["id"], "w")
    ap = base / "aprovados" / t["id"] / saida
    ap.parent.mkdir(parents=True)
    ap.write_text(texto)


def test_publica_atualiza_slot_e_retoma_dependente(tmp_path):
    repo, slot = _repo(tmp_path)
    base = tmp_path / "base"
    paths = SimpleNamespace(state=base / "estado")
    a = _pedir(paths, "A", "dc/a.py")
    b = _pedir(paths, "B", "dc/b.py", depende=["A"], deps_ids=[a["id"]])
    fila.pausar(paths, b["id"])
    _concluir(paths, a, base, "dc/a.py", "X = 1\n")
    (slot / "dc").mkdir()
    (slot / "dc" / "em_curso.py").write_text("nao rastreado\n")
    (slot / "dc" / "a.py").write_text("X = 1\n")  # cópia deixada pelo worker

    rel = pub.publicar(base, repo, {"ps4": slot}, fila, rodar_oraculo=lambda r, o: True, rodar_suite=SUITE_OK)

    assert rel["publicadas"] == ["A"]
    assert rel["retomadas"] == ["B"]
    assert rel["slots"] == {"ps4": "ok"}
    assert (slot / "dc" / "a.py").read_text() == "X = 1\n"
    assert (slot / "dc" / "em_curso.py").exists()
    assert {t["etapa"]: t["estado"] for t in fila.listar(paths)}["B"] == "PENDENTE"
    # idempotente
    rel2 = pub.publicar(base, repo, {"ps4": slot}, fila, rodar_oraculo=lambda r, o: True, rodar_suite=SUITE_OK)
    assert rel2["publicadas"] == [] and rel2["retomadas"] == []


def test_oraculo_falho_no_repo_nao_publica_nem_libera(tmp_path):
    repo, slot = _repo(tmp_path)
    base = tmp_path / "base"
    paths = SimpleNamespace(state=base / "estado")
    a = _pedir(paths, "A", "dc/a.py")
    b = _pedir(paths, "B", "dc/b.py", depende=["A"], deps_ids=[a["id"]])
    fila.pausar(paths, b["id"])
    _concluir(paths, a, base, "dc/a.py", "X = 1\n")

    rel = pub.publicar(base, repo, {"ps4": slot}, fila, rodar_oraculo=lambda r, o: False, rodar_suite=SUITE_OK)

    assert rel["recusadas"] == ["A"] and rel["publicadas"] == []
    assert not (repo / "dc" / "a.py").exists()
    assert rel["retomadas"] == []


def test_refacao_rn_satisfaz_dependencia(tmp_path):
    repo, slot = _repo(tmp_path)
    base = tmp_path / "base"
    paths = SimpleNamespace(state=base / "estado")
    b = _pedir(paths, "B", "dc/b.py", depende=["A"])
    fila.pausar(paths, b["id"])
    a2 = _pedir(paths, "A-r2", "dc/a.py")
    _concluir(paths, a2, base, "dc/a.py", "X = 2\n")
    rel = pub.publicar(base, repo, {"ps4": slot}, fila, rodar_oraculo=lambda r, o: True, rodar_suite=SUITE_OK)
    assert rel["publicadas"] == ["A-r2"] and rel["retomadas"] == ["B"]


def test_nao_libera_se_slot_consumidor_nao_tem_a_saida(tmp_path):
    repo, slot = _repo(tmp_path)
    base = tmp_path / "base"
    paths = SimpleNamespace(state=base / "estado")
    a = _pedir(paths, "A", "dc/a.py")
    orc = {"tipo": "ia_codigo", "saida": "dc/b.py", "oraculo": "tests/test_a.py", "modelo": "m", "depende": ["A"]}
    b = fila.pedir(paths, "dc", "pacote", "B", orcamento=orc, recurso_preferido="ollama")
    fila.pausar(paths, b["id"])
    _concluir(paths, a, base, "dc/a.py", "X = 1\n")
    outro = tmp_path / "slot_sem_atualizar"
    _git(repo, "worktree", "add", "-q", "--detach", str(outro))
    (outro / "dc").mkdir()
    (outro / "dc" / "a.py").write_text("diferente\n")  # sobra reprovada: vai para slot_sobras
    rel = pub.publicar(base, repo, {"ps4": slot, "ollama": outro}, fila, rodar_oraculo=lambda r, o: True, rodar_suite=SUITE_OK)
    assert rel["publicadas"] == ["A"] and rel["slots"]["ollama"] == "ok"
    assert (outro / "dc" / "a.py").read_text() == "X = 1\n"
    assert [p.read_text() for p in (base / "slot_sobras" / "ollama").rglob("a.py")] == ["diferente\n"]
    assert rel["retomadas"] == ["B"]


def test_sincronizar_slot_nao_move_saida_em_execucao(tmp_path):
    repo, slot = _repo(tmp_path)
    (repo / "dc").mkdir()
    (repo / "dc" / "a.py").write_text("X = 1\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "a")
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
    (slot / "dc").mkdir()
    (slot / "dc" / "a.py").write_text("em curso\n")
    r = pub._sincronizar_slot(slot, head, tmp_path / "sobras", {"dc/a.py"})
    assert r != "ok" and (slot / "dc" / "a.py").read_text() == "em curso\n"


def test_rota_substituta_publica_ponte_e_libera_dependente_da_antiga(tmp_path):
    repo, slot = _repo(tmp_path)
    base = tmp_path / "base"
    paths = SimpleNamespace(state=base / "estado")
    velha = fila.pedir(paths, "dc", "pacote", "M02-02-iso", max_tentativas=1, orcamento={
        "tipo": "ia_codigo", "saida": "dc/iso_velho.py", "oraculo": "tests/test_a.py", "modelo": "m"})
    fila.reservar(paths, "w", lease_segundos=60)
    fila.falhar(paths, velha["id"], "w", "E x")
    dep = fila.pedir(paths, "dc", "pacote", "M03-01-dep", orcamento={
        "tipo": "ia_codigo", "saida": "dc/dep.py", "oraculo": "tests/test_a.py", "modelo": "m", "depende": ["M02-02-iso"]})
    fila.pausar(paths, dep["id"])
    nova = fila.pedir(paths, "dc", "pacote", "M06-04-iso_v2", orcamento={
        "tipo": "ia_codigo", "saida": "dc/iso_v2.py", "oraculo": "tests/test_a.py", "modelo": "m",
        "substitui": ["M02-02-iso"], "substitui_final": True})
    _concluir(paths, nova, base, "dc/iso_v2.py", "def ler():\n    return 1\n_ajuda = 2\n")
    rel = pub.publicar(base, repo, {"ps4": slot}, fila, rodar_oraculo=lambda r, o: True, rodar_suite=SUITE_OK)
    assert "ponte:M02-02-iso" in rel["publicadas"] and rel["retomadas"] == ["M03-01-dep"]
    ponte = (repo / "dc" / "iso_velho.py").read_text()
    assert 'import_module("dc.iso_v2")' in ponte and (slot / "dc" / "iso_velho.py").exists()
    rel2 = pub.publicar(base, repo, {"ps4": slot}, fila, rodar_oraculo=lambda r, o: True, rodar_suite=SUITE_OK)
    assert rel2["pontes"] == [] and rel2["publicadas"] == []


def test_nao_retoma_dependente_durante_drenagem(tmp_path):
    repo, slot = _repo(tmp_path)
    base = tmp_path / "base"
    paths = SimpleNamespace(state=base / "estado")
    a = _pedir(paths, "A", "dc/a.py")
    b = _pedir(paths, "B", "dc/b.py", depende=["A"])
    fila.pausar(paths, b["id"])
    _concluir(paths, a, base, "dc/a.py", "X = 1\n")
    (base / "drenagem.json").write_text("[]")
    rel = pub.publicar(base, repo, {"ps4": slot}, fila, rodar_oraculo=lambda r, o: True, rodar_suite=SUITE_OK)
    assert rel["publicadas"] == ["A"] and rel["retomadas"] == []
    assert [t["estado"] for t in fila.listar(paths) if t["etapa"] == "B"] == ["PAUSADA"]


def test_nao_republica_aprovado_ja_publicado(tmp_path):
    repo, slot = _repo(tmp_path)
    base = tmp_path / "base"
    paths = SimpleNamespace(state=base / "estado")
    t = _pedir(paths, "M01-01-x", "dc/x.py")
    _concluir(paths, t, base, "dc/x.py", "V = 1\n")
    r = pub.publicar(base, repo, {}, fila, rodar_oraculo=lambda *a: True, rodar_suite=SUITE_OK)
    assert r["publicadas"] == ["M01-01-x"]
    (repo / "dc" / "x.py").write_text("V = 2  # integração posterior\n")
    _git(repo, "commit", "-qam", "Integra versão nova")
    r = pub.publicar(base, repo, {}, fila, rodar_oraculo=lambda *a: True, rodar_suite=SUITE_OK)
    assert r["publicadas"] == [] and (repo / "dc" / "x.py").read_text() == "V = 2  # integração posterior\n"


def test_portao_recusa_remocao_de_funcoes_e_falha_nova_na_suite():
    from dc.native.oraculo_isolado import simbolos_removidos
    antes = b"def process():\n    pass\n\ndef parse_sfo(d):\n    return d\nLIMITE = 3\n"
    assert simbolos_removidos(antes, b"def resumir_entradas(e):\n    return e\n", "dc/intake.py") == ["LIMITE", "parse_sfo", "process"]
    assert simbolos_removidos(antes, antes + b"\ndef nova():\n    pass\n", "dc/intake.py") == []
    assert simbolos_removidos(None, b"x=1\n", "dc/novo.py") == []
    assert simbolos_removidos(antes, b"def (:\n", "dc/intake.py") == ["<não compila>"]


def test_portao_recusa_falha_nova_na_suite_e_desfaz(tmp_path):
    repo, slot = _repo(tmp_path)
    (repo / "dc").mkdir()
    (repo / "dc" / "a.py").write_text("def velha():\n    return 1\n")
    _git(repo, "add", "-A"); _git(repo, "commit", "-q", "-m", "a")
    base = tmp_path / "base"
    paths = SimpleNamespace(state=base / "estado")
    t = _pedir(paths, "A", "dc/a.py")
    _concluir(paths, t, base, "dc/a.py", "def velha():\n    return 1\n\ndef nova():\n    return 2\n")
    vistos = []
    def suite(r):
        vistos.append(Path(r).name)
        return {"completo": True, "falhas": [] if len(vistos) == 1 else ["tests/test_x.py::test_y"], "resumo": ""}
    rel = pub.publicar(base, repo, {}, fila, rodar_oraculo=lambda r, o: True, rodar_suite=suite)
    assert rel["recusadas"] == ["A"] and "test_x.py::test_y" in rel["motivos"]["A"]
    assert vistos[0] == "suite-head"  # base medida numa cópia do HEAD, não no repositório de trabalho
    assert (repo / "dc" / "a.py").read_text() == "def velha():\n    return 1\n"  # rollback
    assert "suíte completa" in (base / "estado" / "recusas-portao.jsonl").read_text(encoding="utf-8")


def test_tarefa_publicada_sai_dos_oraculos_pendentes(tmp_path):
    from tools.publicar_aprovados import _tirar_pendente
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "oraculos_pendentes.txt").write_text("# lista\ntest_a.py\ntest_b.py\n", encoding="utf-8")
    assert _tirar_pendente(tmp_path, "test_a.py") is True
    assert (tmp_path / "tests" / "oraculos_pendentes.txt").read_text(encoding="utf-8") == "# lista\ntest_b.py\n"
    assert _tirar_pendente(tmp_path, "test_a.py") is False


def test_worker_busca_spec_no_historico_quando_slot_esta_atras(tmp_path):
    import subprocess
    from dc.native.worker_ia import _do_git
    r = tmp_path / "r"
    r.mkdir()
    g = lambda *a: subprocess.run(["git", *a], cwd=r, capture_output=True, check=True)
    g("init", "-q"); g("config", "user.email", "t@t"); g("config", "user.name", "t")
    (r / "specs").mkdir()
    (r / "specs" / "x.md").write_text("spec", encoding="utf-8")
    g("add", "."); g("commit", "-q", "-m", "spec")
    (r / "specs" / "x.md").unlink()
    assert _do_git(r, "specs/x.md", r / "specs" / "x.md") and (r / "specs" / "x.md").read_text(encoding="utf-8") == "spec"
    assert not _do_git(r, "specs/nao.md", r / "specs" / "nao.md")


def test_candidato_superado_por_integracao_posterior_nao_sobrescreve(tmp_path):
    import time as _t
    repo, slot = _repo(tmp_path)
    base = tmp_path / "base"
    paths = SimpleNamespace(state=base / "estado")
    t = _pedir(paths, "M01-02-v2", "dc/y.py")
    _concluir(paths, t, base, "dc/y.py", "V = 'candidato antigo'\n")
    (base / "estado").mkdir(parents=True, exist_ok=True)
    # aprovação antiga; depois o Codex integra à mão uma versão revisada do mesmo arquivo
    fila.listar(paths)  # garante a fila gravada
    import json
    arq = next((base / "estado").rglob("fila.json"))
    d = json.loads(arq.read_text("utf-8"))
    for x in (d if isinstance(d, list) else d.get("tarefas", [])):
        if x["id"] == t["id"]:
            x["atualizado_em"] = _t.time() - 3600
    arq.write_text(json.dumps(d), "utf-8")
    (repo / "dc").mkdir(exist_ok=True)
    (repo / "dc" / "y.py").write_text("V = 'revisada pelo Codex'\n")
    _git(repo, "add", "-A"); _git(repo, "commit", "-q", "-m", "Integra versão revisada")
    r = pub.publicar(base, repo, {}, fila, rodar_oraculo=lambda *a: True, rodar_suite=SUITE_OK)
    assert r["publicadas"] == [] and r.get("superadas") == ["M01-02-v2"]
    assert (repo / "dc" / "y.py").read_text() == "V = 'revisada pelo Codex'\n"


def test_nuvem_recusada_vai_para_modelo_local_e_nunca_o_contrario():
    import pytest
    from dc.native.worker_ia import _chamar_com_local
    chamados = []

    def chamar(m, p, timeout=None):
        chamados.append(m)
        if m.startswith("nuvem"):
            raise PermissionError("prompt contém dado pessoal/caminho local; não enviado à nuvem")
        if m == "ps4-27b":
            raise OSError("PS4 desligado")
        return {"texto": "ok"}
    r = _chamar_com_local(chamar, "nuvem:auto", "p", 10)
    assert chamados == ["nuvem:auto", "ps4-27b", "ollama:qwen2.5-coder:7b"] and r["redirecionado_de"] == "nuvem:auto"

    def local_falha(m, p, timeout=None):
        raise PermissionError("x")
    with pytest.raises(PermissionError):
        _chamar_com_local(local_falha, "ollama:qwen2.5-coder:7b", "p", 10)  # local nunca sobe para a nuvem
