import subprocess
from pathlib import Path
from types import SimpleNamespace

from dc.native import fila
from tools import publicar_aprovados as pub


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

    rel = pub.publicar(base, repo, {"ps4": slot}, fila, rodar_oraculo=lambda r, o: True)

    assert rel["publicadas"] == ["A"]
    assert rel["retomadas"] == ["B"]
    assert rel["slots"] == {"ps4": "ok"}
    assert (slot / "dc" / "a.py").read_text() == "X = 1\n"
    assert (slot / "dc" / "em_curso.py").exists()
    assert {t["etapa"]: t["estado"] for t in fila.listar(paths)}["B"] == "PENDENTE"
    # idempotente
    rel2 = pub.publicar(base, repo, {"ps4": slot}, fila, rodar_oraculo=lambda r, o: True)
    assert rel2["publicadas"] == [] and rel2["retomadas"] == []


def test_oraculo_falho_no_repo_nao_publica_nem_libera(tmp_path):
    repo, slot = _repo(tmp_path)
    base = tmp_path / "base"
    paths = SimpleNamespace(state=base / "estado")
    a = _pedir(paths, "A", "dc/a.py")
    b = _pedir(paths, "B", "dc/b.py", depende=["A"], deps_ids=[a["id"]])
    fila.pausar(paths, b["id"])
    _concluir(paths, a, base, "dc/a.py", "X = 1\n")

    rel = pub.publicar(base, repo, {"ps4": slot}, fila, rodar_oraculo=lambda r, o: False)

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
    rel = pub.publicar(base, repo, {"ps4": slot}, fila, rodar_oraculo=lambda r, o: True)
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
    rel = pub.publicar(base, repo, {"ps4": slot, "ollama": outro}, fila, rodar_oraculo=lambda r, o: True)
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
    rel = pub.publicar(base, repo, {"ps4": slot}, fila, rodar_oraculo=lambda r, o: True)
    assert "ponte:M02-02-iso" in rel["publicadas"] and rel["retomadas"] == ["M03-01-dep"]
    ponte = (repo / "dc" / "iso_velho.py").read_text()
    assert 'import_module("dc.iso_v2")' in ponte and (slot / "dc" / "iso_velho.py").exists()
    rel2 = pub.publicar(base, repo, {"ps4": slot}, fila, rodar_oraculo=lambda r, o: True)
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
    rel = pub.publicar(base, repo, {"ps4": slot}, fila, rodar_oraculo=lambda r, o: True)
    assert rel["publicadas"] == ["A"] and rel["retomadas"] == []
    assert [t["estado"] for t in fila.listar(paths) if t["etapa"] == "B"] == ["PAUSADA"]


def test_nao_republica_aprovado_ja_publicado(tmp_path):
    repo, slot = _repo(tmp_path)
    base = tmp_path / "base"
    paths = SimpleNamespace(state=base / "estado")
    t = _pedir(paths, "M01-01-x", "dc/x.py")
    _concluir(paths, t, base, "dc/x.py", "V = 1\n")
    r = pub.publicar(base, repo, {}, fila, rodar_oraculo=lambda *a: True)
    assert r["publicadas"] == ["M01-01-x"]
    (repo / "dc" / "x.py").write_text("V = 2  # integração posterior\n")
    _git(repo, "commit", "-qam", "Integra versão nova")
    r = pub.publicar(base, repo, {}, fila, rodar_oraculo=lambda *a: True)
    assert r["publicadas"] == [] and (repo / "dc" / "x.py").read_text() == "V = 2  # integração posterior\n"
