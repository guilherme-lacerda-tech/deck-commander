import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

from dc.native import fila
from tools import integrar_implementacoes as ii


def _git(cwd, *a):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True)


def _ambiente(tmp_path):
    repo = tmp_path / "repo"
    (repo / "tests").mkdir(parents=True)
    (repo / "tests" / "test_x.py").write_text("from dc.x import f\n\ndef test_f():\n    assert f() == 1\n")
    (repo / "tests" / "test_y.py").write_text("from dc.y import g\n\ndef test_g():\n    assert g() == 2\n")
    (repo / "dc").mkdir()
    (repo / "dc" / "__init__.py").write_text("")
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "t")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    base = tmp_path / "base"
    paths = SimpleNamespace(state=base / "estado")
    return repo, base, paths


def _pedir(paths, etapa, saida, oraculo, depende=None):
    orc = {"tipo": "ia_codigo", "saida": saida, "oraculo": oraculo, "modelo": "m"}
    if depende:
        orc["depende"] = depende
    return fila.pedir(paths, "dc", "pacote", etapa, orcamento=orc)


def _impl(staging, etapa, saida, texto):
    f = staging / "implementacoes" / etapa / saida
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(texto)


def test_aceita_rota_em_ordem_e_cancela_refacoes(tmp_path):
    repo, base, paths = _ambiente(tmp_path)
    _pedir(paths, "X", "dc/x.py", "tests/test_x.py")
    rx2 = _pedir(paths, "X-r2", "dc/x.py", "tests/test_x.py")
    _pedir(paths, "Y", "dc/y.py", "tests/test_y.py", depende=["X"])
    st = tmp_path / "st"
    _impl(st, "Y", "dc/y.py", "from dc.x import f\n\ndef g():\n    return f() + 1\n")
    _impl(st, "X", "dc/x.py", "def f():\n    return 1\n")
    rel = ii.integrar(st, base, repo, fila)
    assert rel["aceitas"] == ["X", "Y"], rel
    est = {t["etapa"]: t["estado"] for t in fila._ler(paths)}
    assert est == {"X": "CANCELADA", "X-r2": "CONCLUIDA", "Y": "CONCLUIDA"}
    assert (base / "aprovados" / rx2["id"] / "dc" / "x.py").is_file()
    assert json.loads((base / "metricas.jsonl").read_text().splitlines()[0])["modelo"] == "chatgpt-impl"
    assert not (repo / "dc" / "x.py").exists()  # repo intocado: quem publica é o publicador


def test_recusa_oraculo_reprovado_codigo_proibido_e_saida_errada(tmp_path):
    repo, base, paths = _ambiente(tmp_path)
    _pedir(paths, "X", "dc/x.py", "tests/test_x.py")
    _pedir(paths, "Y", "dc/y.py", "tests/test_y.py")
    _pedir(paths, "Z", "dc/z.py", "tests/test_x.py")
    st = tmp_path / "st"
    _impl(st, "X", "dc/x.py", "def f():\n    return 99\n")
    _impl(st, "Y", "dc/y.py", "import subprocess\n\ndef g():\n    return 2\n")
    _impl(st, "Z", "dc/outro.py", "def f():\n    return 1\n")
    rel = ii.integrar(st, base, repo, fila)
    assert rel["aceitas"] == []
    assert set(rel["recusadas"]) == {"X", "Y", "Z"}
    assert all(t["estado"] == "PENDENTE" for t in fila._ler(paths))


def test_pula_etapa_em_execucao(tmp_path):
    repo, base, paths = _ambiente(tmp_path)
    t = _pedir(paths, "X", "dc/x.py", "tests/test_x.py")
    fila.reservar(paths, "w", lease_segundos=60)
    st = tmp_path / "st"
    _impl(st, "X", "dc/x.py", "def f():\n    return 1\n")
    rel = ii.integrar(st, base, repo, fila)
    assert "X" in rel["puladas"] and fila._ler(paths)[0]["estado"] == "EM_EXECUCAO"


def test_revisao_manual_libera_achado_estatico(tmp_path):
    repo, base, paths = _ambiente(tmp_path)
    _pedir(paths, "X", "dc/x.py", "tests/test_x.py")
    st = tmp_path / "st"
    _impl(st, "X", "dc/x.py", "from pathlib import Path\n\ndef f():\n    return 1\n\ndef _limpa(p):\n    Path(p).unlink()\n")
    assert ii.integrar(st, base, repo, fila)["recusadas"]
    rel = ii.integrar(st, base, repo, fila, revisadas={"X": "unlink só da saída parcial"})
    assert rel["aceitas"] == ["X"] and "X" in rel["liberadas_por_revisao"]


def test_pendente_so_tenta_com_dependencia_concluida(tmp_path):
    repo, base, paths = _ambiente(tmp_path)
    x = _pedir(paths, "X", "dc/x.py", "tests/test_x.py")
    _pedir(paths, "Y", "dc/y.py", "tests/test_y.py", depende=["X"])
    st = tmp_path / "st"
    _impl(st, "Y", "dc/y.py", "def g():\n    return 2\n")
    (base / "implementacoes_pendentes.json").write_text(json.dumps([{"staging": str(st), "etapa": "Y"}]))
    assert ii.tentar_pendentes(base, repo, fila) == {}  # X ainda não concluída
    r = fila.reservar(paths, "w", lease_segundos=60)
    fila.concluir(paths, r["id"], "w")
    assert ii.tentar_pendentes(base, repo, fila) == {"Y": "aceita"}
    assert json.loads((base / "implementacoes_pendentes.json").read_text()) == []
