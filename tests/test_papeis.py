"""Perfis do bot (2.0 §33): primeiro pareado é dono; convidado só olha, busca e marca."""
from dc import bot
from dc.paths import get_paths


def _bot(tmp_path):
    x = bot.Bot(get_paths(tmp_path).ensure(), "T")
    x.cfg["allowed"] = [1, 2]
    x.call = lambda *a, **k: []
    return x


def test_convidado_nao_baixa_nem_configura(tmp_path):
    x = _bot(tmp_path)
    assert x.handle(2, 9, "/papel 2 convidado") == "Usuário 2: convidado."
    assert "convidado" in x.handle(2, 9, "/add magnet:?xt=urn:btih:" + "a" * 40)
    assert "convidado" in x.handle(2, 9, "/atualizar")
    assert "convidado" in x.handle(2, 9, "/comandonovoqualquer")  # o que não está na lista fica bloqueado
    assert "convidado" not in x.handle(2, 9, "/desejos")
    assert "convidado" in x.handle_message({"from": {"id": 2}, "chat": {"id": 9}, "text": "magnet:?xt=urn:btih:" + "b" * 40})


def test_so_dono_muda_e_primeiro_e_sempre_dono(tmp_path):
    x = _bot(tmp_path)
    x.handle(1, 9, "/papel 2 convidado")
    assert x.handle(2, 9, "/papel 2 dono") == "Só o dono muda os perfis."
    assert x.handle(1, 9, "/papel 1 convidado") == "O primeiro pareado é sempre dono."
    assert "• 2 — convidado" in x.handle(1, 9, "/papel")
