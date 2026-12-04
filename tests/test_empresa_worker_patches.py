from __future__ import annotations

import pytest

from dc.empresa_worker import _aplicar_patch_isolado


def diff(old, new):
    return f"--- a/alvo.py\n+++ b/alvo.py\n@@ -1 +1 @@\n-{old}\n+{new}\n"

def test_marcadores_invalidos_sao_rejeitados(tmp_path):
    (tmp_path / "alvo.py").write_text("errado\n")
    with pytest.raises(ValueError):
        _aplicar_patch_isolado(tmp_path, "--- a/alvo.py\n+++ b/alvo.py\n+sem_hunk\n", {"alvo.py"}, can_write=True)

def test_patch_valido_muda_arquivo_e_hash(tmp_path):
    target = tmp_path / "alvo.py"; target.write_text("errado\n")
    result = _aplicar_patch_isolado(tmp_path, diff("errado", "correto"), {"alvo.py"}, can_write=True)
    assert target.read_text() == "correto\n" and result["before"] != result["after"]

def test_sem_permissao_nao_escreve(tmp_path):
    (tmp_path / "alvo.py").write_text("errado\n")
    with pytest.raises(PermissionError):
        _aplicar_patch_isolado(tmp_path, diff("errado", "correto"), {"alvo.py"}, can_write=False)

def test_arquivo_fora_do_escopo_e_recusado(tmp_path):
    (tmp_path / "alvo.py").write_text("errado\n")
    with pytest.raises(PermissionError):
        _aplicar_patch_isolado(tmp_path, diff("errado", "correto").replace("alvo.py", "../segredo.py"), {"alvo.py"}, can_write=True)
