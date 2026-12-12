import io
import urllib.error

import pytest

from dc.native import ia_nuvem as n


def test_guarda_privacidade_e_custo():
    for p in ("ver C:\\Users\\fulano\\saves", "contato fulano.teste@exemplo.com", "fone (11) 91234-5678"):
        with pytest.raises(PermissionError):
            n.chamar("nuvem:auto", p)
    with pytest.raises(PermissionError):
        n._openrouter("openai/gpt-5", "x", 5)


def test_429_troca_de_provedor_e_pausa(monkeypatch):
    n._pausa.clear()
    chamados = []

    def gem(m, p, t):
        chamados.append("g"); raise urllib.error.HTTPError("u", 429, "lim", {}, io.BytesIO())

    def opr(m, p, t):
        chamados.append(m); return {"texto": "ok", "cortada": False, "tokens_saida": 1}
    monkeypatch.setattr(n, "_gemini", gem)
    monkeypatch.setattr(n, "_openrouter", opr)
    r = n.chamar("nuvem:auto", "codigo")
    assert r["backend"].startswith("openrouter:") and chamados[0] == "g"
    n.chamar("nuvem:auto", "codigo")
    assert chamados.count("g") == 1  # gemini em pausa após 429


def test_resposta_vazia_tenta_proximo_e_erro_final_explica(monkeypatch):
    n._pausa.clear()
    monkeypatch.setattr(n, "_gemini", lambda m, p, t: {"texto": " ", "cortada": False, "tokens_saida": 0})
    monkeypatch.setattr(n, "_openrouter", lambda m, p, t: (_ for _ in ()).throw(TimeoutError("lento")))
    with pytest.raises(RuntimeError, match="nenhum provedor"):
        n.chamar("nuvem:auto", "codigo")
