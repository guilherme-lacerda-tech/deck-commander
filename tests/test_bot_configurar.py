"""Configuração pelo bot (pedido do dono, 28/11/2026): /capas e /conquistas configurar guardam a chave, apagam a
mensagem com a chave e não deixam nada no chat; atualização automática aplica sozinha só na tomada e sem jogo."""
import io
import json
import subprocess

import pytest

from dc import atualizar, bot, conquistas, syncer
from dc.paths import get_paths


@pytest.fixture
def x(tmp_path, monkeypatch):
    b = bot.Bot(get_paths(tmp_path).ensure(), "TOK")
    b.cfg["allowed"] = [1]
    b.sent, b.chamadas = [], []
    b.call = lambda method, **kw: (b.chamadas.append((method, kw)), b.sent.append(kw) if method == "sendMessage" else None)[-1] or []
    b.limited = lambda uid: False
    monkeypatch.setattr(syncer, "_cfg", lambda p: {"downloads_root": str(tmp_path / "dl")})
    monkeypatch.setattr(bot.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0))
    return b


def msg(b, text, mid=77):
    return b.handle_message({"from": {"id": 1}, "chat": {"id": 9}, "text": text, "message_id": mid})


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_capas_sem_chave_explica(x):
    r = msg(x, "/capas")
    assert "steamgriddb.com/profile/preferences/api" in r and "/capas SUA_CHAVE" in r


def test_capas_guarda_chave_valida_e_apaga_a_mensagem(x, monkeypatch):
    monkeypatch.setattr(bot.urllib.request, "urlopen", lambda req, timeout: Resp(json.dumps({"success": True}).encode()))
    r = msg(x, "/capas " + "a1" * 16)
    assert r.startswith("✅") and (x.paths.secrets / "steamgriddb").read_text().strip() == "a1" * 16
    assert ("deleteMessage", {"chat_id": 9, "message_id": 77}) in x.chamadas


def test_capas_chave_recusada_nao_guarda(x, monkeypatch):
    def recusa(req, timeout):
        raise bot.urllib.error.HTTPError(req.full_url, 401, "no", {}, None)
    monkeypatch.setattr(bot.urllib.request, "urlopen", recusa)
    assert "recusou" in msg(x, "/capas " + "b2" * 16)
    assert not (x.paths.secrets / "steamgriddb").exists()


def test_conquistas_configurar(x, monkeypatch):
    monkeypatch.setattr(conquistas, "salvar", lambda paths, u, c: f"Conta {u} ligada: 10 pontos.")
    assert "Web API Key" in msg(x, "/conquistas")  # sem conta: explica como ligar
    r = msg(x, "/conquistas configurar Fulano ABCDEF0123456789ABCDEF0123456789")
    assert "Conta Fulano ligada" in r and any(m == "deleteMessage" for m, _ in x.chamadas)


def test_checklist(x):
    r = msg(x, "/configurar")
    assert "⬜ Capas dos jogos" in r and "✅ Atualização automática" in r


def test_atualizacao_automatica_so_na_tomada_e_sem_jogo(tmp_path, monkeypatch):
    paths = get_paths(tmp_path).ensure()
    monkeypatch.setattr(atualizar, "versao_local", lambda home=None: "aaaaaaa")
    atualizar._cache(paths).write_text(json.dumps({"nova": {"sha": "b" * 40}, "conferido": 1000}))
    monkeypatch.setattr(atualizar, "_a_frente", lambda local, remoto, get_json=None: True)
    aplicados = []

    def aplicar(p, sha):
        aplicados.append(sha)
        return "✅ Atualizando…"
    assert atualizar.automatico(paths, jogo_aberto=lambda: True, na_tomada=lambda: True, aplicar_fn=aplicar, agora=1000) is None
    assert atualizar.automatico(paths, jogo_aberto=lambda: False, na_tomada=lambda: False, aplicar_fn=aplicar, agora=1000) is None
    r = atualizar.automatico(paths, jogo_aberto=lambda: False, na_tomada=lambda: True, aplicar_fn=aplicar, agora=1000)
    assert r.startswith("🔄") and aplicados == ["b" * 40]
    # mesma versão: não tenta de novo antes de 6 h
    assert atualizar.automatico(paths, jogo_aberto=lambda: False, na_tomada=lambda: True, aplicar_fn=aplicar, agora=2000) is None
    atualizar._cache(paths).write_text(json.dumps({"nova": {"sha": "b" * 40}, "conferido": 1000 + 7 * 3600}))
    atualizar.definir_automatica(paths, False)
    assert atualizar.automatico(paths, jogo_aberto=lambda: False, na_tomada=lambda: True, aplicar_fn=aplicar,
                                agora=1000 + 7 * 3600) is None



def test_aviso_velho_nunca_instala_versao_mais_antiga(tmp_path, monkeypatch):
    """Falha real 29/11/2026: o "avisado" de 26/11 ficou guardado e a atualização automática instalou essa versão
    MAIS VELHA por cima da implantada. Agora só vale a última consulta, conferida de novo com o GitHub."""
    paths = get_paths(tmp_path).ensure()
    monkeypatch.setattr(atualizar, "versao_local", lambda home=None: "69c45ff")
    atualizar._cache(paths).write_text(json.dumps({"avisado": "4b265ce" + "0" * 33, "nova": None, "conferido": 1000}))
    aplicar = lambda p, sha: "aplicou"  # noqa: E731
    assert atualizar.automatico(paths, jogo_aberto=lambda: False, na_tomada=lambda: True, aplicar_fn=aplicar, agora=1000) is None
    atualizar._cache(paths).write_text(json.dumps({"nova": {"sha": "4b265ce" + "0" * 33}, "conferido": 1000}))
    assert atualizar.automatico(paths, jogo_aberto=lambda: False, na_tomada=lambda: True, aplicar_fn=aplicar, agora=1000,
                                a_frente_fn=lambda l, r: False) is None  # GitHub diz que não está à frente
    assert atualizar.automatico(paths, jogo_aberto=lambda: False, na_tomada=lambda: True, aplicar_fn=aplicar,
                                agora=1000 + 30 * 3600, a_frente_fn=lambda l, r: True) is None  # consulta velha
    monkeypatch.setattr(atualizar, "versao_local", lambda home=None: "")
    assert atualizar.automatico(paths, jogo_aberto=lambda: False, na_tomada=lambda: True, aplicar_fn=aplicar, agora=1000,
                                a_frente_fn=lambda l, r: True) is None  # sem saber a versão instalada: não mexe
