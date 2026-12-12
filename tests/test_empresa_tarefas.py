import json
import subprocess

import pytest

from tools import empresa_tarefas as D


def _repo(tmp_path):
    r = tmp_path / "repo"
    (r / "dc").mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=r)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=r)  # sem depender da identidade global
    subprocess.run(["git", "config", "user.name", "t"], cwd=r)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "b"], cwd=r)
    return r


ORACULO = "from dc.soma import soma\n\ndef test_soma():\n    assert soma(2, 3) == 5\n"


def test_pedir_congela_oraculo_e_entra_na_fila(tmp_path, monkeypatch):
    base, repo = tmp_path / "base", _repo(tmp_path)
    slot = tmp_path / "slot"
    slot.mkdir()
    base.mkdir()
    (base / "slots.json").write_text(json.dumps({"ollama": str(slot)}))
    monkeypatch.setattr(D, "REPO", repo)
    t = D.pedir(base, repo, frente="dc-ports", etapa="DELEG-SOMA", saida="dc/soma.py", spec="Somar.", oraculo=ORACULO, ia="ollama")
    assert t["frente"] == "dc-ports" and t["orcamento"]["oraculo"] == "tests/test_deleg_deleg_soma.py"
    assert (slot / "tests/test_deleg_deleg_soma.py").read_text() == ORACULO  # o worker lê no slot
    assert "test_deleg_deleg_soma.py" in (repo / "tests/oraculos_pendentes.txt").read_text()  # pendente até publicar
    assert "Delega DELEG-SOMA" in subprocess.run(["git", "log", "-1", "--format=%s"], cwd=repo, capture_output=True, text=True).stdout
    with pytest.raises(ValueError, match="congelado"):
        D.pedir(base, repo, frente="dc-ports", etapa="DELEG-SOMA", saida="dc/soma.py", spec="Somar.", oraculo=ORACULO + "#x\n")
    st = D.status(base, solicitante="codex")
    assert st[0]["etapa"] == "DELEG-SOMA" and st[0]["estado"] == "PENDENTE"
    assert D.resultado(base, t["id"][:8])["aprovado"] is None


def test_pedir_recusa_oraculo_perigoso_e_saida_errada(tmp_path):
    base, repo = tmp_path / "base", _repo(tmp_path)
    base.mkdir()
    with pytest.raises(ValueError, match="rede"):
        D.pedir(base, repo, frente="dc-produto", etapa="DELEG-X1", saida="dc/x.py", spec="s",
                oraculo="import subprocess\ndef test_x():\n    pass\n", commit=False)
    with pytest.raises(ValueError, match="dentro de tools/"):
        D.pedir(base, repo, frente="gl-roblox", etapa="DELEG-X2", saida="dc/x.py", spec="s", oraculo=ORACULO, commit=False)
