from types import SimpleNamespace

from dc.native import fila, projetos


def _p(tmp_path):
    return SimpleNamespace(state=tmp_path)


def test_cota_dinamica_e_fila_unica(tmp_path):
    p = _p(tmp_path)
    for i in range(6):
        fila.pedir(p, "dc", "x", f"dc-{i}", frente="dc-produto", prioridade=10)
        fila.pedir(p, "gl", "roblox", f"gl-{i}", frente="gl-roblox", prioridade=1)
    ordem = [projetos.empresa(fila.reservar(p, "w", agora=1000 + i)) for i in range(10)]
    assert ordem.count("deck-commander") == 6 and ordem.count("gl-games") == 4  # 60/40 mesmo com prioridade menor
    # GL sem fila: Deck Commander usa tudo
    p2 = _p(tmp_path / "b")
    for i in range(3):
        fila.pedir(p2, "dc", "x", f"a{i}", frente="dc-ports")
    assert [projetos.empresa(fila.reservar(p2, "w", agora=10 + i)) for i in range(3)] == ["deck-commander"] * 3


def test_classifica_tarefas_antigas_e_config(tmp_path):
    assert projetos.frente({"orcamento": {"saida": "dc/traducao/ia.py"}}) == "dc-traducao"
    assert projetos.frente({"orcamento": {"saida": "dc/ps4/loader.py"}}) == "dc-ports"
    assert projetos.frente({"orcamento": {"saida": "dc/play.py"}}) == "dc-produto"
    c = projetos.salvar_config(tmp_path, cotas={"deck-commander": 0.5, "gl-games": 0.5})
    assert c["cotas"] == {"deck-commander": 0.5, "gl-games": 0.5}
    import pytest
    with pytest.raises(ValueError):
        projetos.salvar_config(tmp_path, cotas={"outra": 0.3})
    with pytest.raises(ValueError):
        fila.pedir(_p(tmp_path), "x", "y", "z", frente="inexistente")
