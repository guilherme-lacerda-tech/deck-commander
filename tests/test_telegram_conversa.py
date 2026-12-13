"""Janela de conversa com o Telegram: só conversas cadastradas, mensagens como vieram, botões seguros."""
import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from dc import bibliotecas as B, commander_web as W, telegram_fontes as TG
from dc.paths import get_paths


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    monkeypatch.setenv("DC_ROOT", str(tmp_path))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    paths = get_paths().ensure()
    lib = B.salvar(paths, {"nome": "Bot X", "tipo": "telegram", "conversa": "meu_bot", "plataforma": "nes"})
    return paths, lib


# ---- tipos falsos do Telethon (o PC de testes não tem a biblioteca) ----
class KeyboardButton:
    def __init__(self, text): self.text = text
class KeyboardButtonCallback(KeyboardButton): pass
class KeyboardButtonUrl(KeyboardButton):
    def __init__(self, text, url): super().__init__(text); self.url = url
class KeyboardButtonRequestPhone(KeyboardButton): pass
class MessageEntityTextUrl:
    def __init__(self, url): self.url = url


@pytest.fixture
def telethon(monkeypatch):
    types = SimpleNamespace(KeyboardButton=KeyboardButton, KeyboardButtonCallback=KeyboardButtonCallback,
                            KeyboardButtonUrl=KeyboardButtonUrl, KeyboardButtonRequestPhone=KeyboardButtonRequestPhone,
                            MessageEntityTextUrl=MessageEntityTextUrl)
    tl = SimpleNamespace(types=types)
    monkeypatch.setitem(sys.modules, "telethon", SimpleNamespace(errors=SimpleNamespace(RPCError=Exception), tl=tl))
    monkeypatch.setitem(sys.modules, "telethon.tl", tl)
    monkeypatch.setitem(sys.modules, "telethon.tl.types", types)


def botao(bt):
    return SimpleNamespace(text=bt.text, button=bt, url=getattr(bt, "url", None))


class Msg:
    def __init__(self, mid, texto="", out=False, botoes=None, foto=False, doc=None, links=()):
        self.id, self.message, self.out = mid, texto, out
        self.buttons = [[botao(b) for b in linha] for linha in (botoes or [])] or None
        self.photo = object() if foto else None
        self.document = object() if doc else None
        self.file = SimpleNamespace(name=doc[0], size=doc[1]) if doc else None
        self.date = datetime(2026, 12, 13, tzinfo=timezone.utc)
        self.edit_date = None
        self._links = list(links)
        self.cliques = []

    def get_entities_text(self):
        return [(MessageEntityTextUrl(u), t) for t, u in self._links]

    async def click(self, i, j):
        self.cliques.append((i, j))
        return SimpleNamespace(message="Pronto!")


class Cliente:
    def __init__(self, msgs):
        self.msgs, self.enviadas = msgs, []

    async def connect(self): pass
    async def disconnect(self): pass
    async def is_user_authorized(self): return True

    async def send_message(self, peer, texto):
        self.enviadas.append((peer, texto))
        return SimpleNamespace(id=99)

    async def get_messages(self, peer, limit=None, ids=None):
        if ids is not None:
            return next((m for m in self.msgs if m.id == ids), None)
        return list(reversed(self.msgs))[:limit]  # Telethon devolve da mais nova para a mais velha

    async def download_media(self, m, file=None, thumb=None):
        Path(file).write_bytes(b"\xff\xd8jpeg")


def rodar(paths, monkeypatch, cli, op, d):
    monkeypatch.setattr(TG, "_cliente", lambda p: cli)
    return asyncio.run(TG._executar(paths, op, d))


def test_le_as_mensagens_como_vieram_com_fotos_links_e_botoes(ctx, telethon, monkeypatch):
    paths, lib = ctx
    msgs = [Msg(1, "/start", out=True),
            Msg(2, "Escolha https://exemplo.org/a", botoes=[[KeyboardButtonCallback("Próxima"),
                                                            KeyboardButtonUrl("Site", "https://exemplo.org")],
                                                           [KeyboardButtonRequestPhone("Meu telefone")]],
                foto=True, links=[("aqui", "https://exemplo.org/oculto")]),
            Msg(3, "", doc=("jogo.torrent", 2048))]
    r = rodar(paths, monkeypatch, Cliente(msgs), "conversa", {"conversa": "meu_bot"})
    assert r["ok"] and [m["id"] for m in r["mensagens"]] == [1, 2, 3]  # ordem de chegada
    m = r["mensagens"][1]
    assert m["texto"] == "Escolha https://exemplo.org/a" and m["foto"] is True
    assert m["links"] == [{"texto": "aqui", "url": "https://exemplo.org/oculto"}]
    assert [[b["tipo"] for b in l] for l in m["botoes"]] == [["callback", "url"], ["outro"]]
    assert r["mensagens"][0]["out"] is True and r["mensagens"][2]["arquivo"] == {"nome": "jogo.torrent", "bytes": 2048}
    assert TG.foto_conversa(paths, "meu_bot", 2).read_bytes().startswith(b"\xff\xd8")
    foto = B.conversa(paths, "conversa_foto", {"biblioteca": lib["id"], "msg_id": 2})
    assert foto["ok"] and foto["dados"].startswith("data:image/jpeg;base64,")


def test_envia_e_toca_em_botao_mas_nao_aciona_botao_de_telefone(ctx, telethon, monkeypatch):
    paths, _ = ctx
    m = Msg(5, "Menu", botoes=[[KeyboardButtonCallback("Ok")], [KeyboardButtonRequestPhone("Telefone")]])
    cli = Cliente([m])
    assert rodar(paths, monkeypatch, cli, "conversa_enviar", {"conversa": "meu_bot", "texto": " oi "})["ok"]
    assert cli.enviadas == [("meu_bot", "oi")]
    r = rodar(paths, monkeypatch, cli, "conversa_clicar", {"conversa": "meu_bot", "msg_id": 5, "linha": 0, "coluna": 0})
    assert r == {"ok": True, "resposta": "Pronto!"} and m.cliques == [(0, 0)]
    r = rodar(paths, monkeypatch, cli, "conversa_clicar", {"conversa": "meu_bot", "msg_id": 5, "linha": 1, "coluna": 0})
    assert not r["ok"] and m.cliques == [(0, 0)]
    assert not rodar(paths, monkeypatch, cli, "conversa_clicar", {"conversa": "meu_bot", "msg_id": 5, "linha": 9,
                                                                  "coluna": 0})["ok"]


def test_so_fala_com_conversa_cadastrada(ctx, telethon, monkeypatch):
    paths, _ = ctx
    cli = Cliente([Msg(1, "pessoal")])
    for op in ("conversa", "conversa_enviar", "conversa_clicar"):
        r = rodar(paths, monkeypatch, cli, op, {"conversa": "amigo_pessoal", "texto": "x"})
        assert not r["ok"]
    assert cli.enviadas == []
    assert not B.conversa(paths, "conversa", {"biblioteca": "nao-existe"})["ok"]


def test_painel_usa_a_conversa_da_biblioteca_e_nao_a_do_cliente(ctx, monkeypatch):
    paths, lib = ctx
    chamadas = []
    monkeypatch.setattr(B, "telegram", lambda p, op, d, **k: chamadas.append((op, d)) or {"ok": True, "mensagens": []})
    cod, r = W.bibliotecas_web(paths, "POST", "/v1/web/telegram/conversa_enviar", {},
                               {"biblioteca": lib["id"], "conversa": "outra", "texto": "olá", "extra": 1})
    assert cod == 200 and r["ok"]
    assert chamadas == [("conversa_enviar", {"conversa": "meu_bot", "texto": "olá"})]
    cod, r = W.bibliotecas_web(paths, "POST", "/v1/web/telegram/conversa", {}, {"biblioteca": lib["id"]})
    assert cod == 200 and r["mensagens"] == []
    assert not B.conversa(paths, "conversa_foto", {"biblioteca": lib["id"], "msg_id": "../x"})["ok"]


def test_leitura_nao_trava_atras_de_uma_pesquisa_em_andamento(ctx, monkeypatch):
    """13/12: com a sessão persistente, ler não entra em fila de ninguém (antes devolvia "ocupado")."""
    paths, lib = ctx
    monkeypatch.setattr(B, "telegram", lambda *a, **k: {"ok": True, "mensagens": [{"id": 1}]})
    trava = B._trava("tg:meu_bot")
    trava.acquire()
    try:
        assert B.conversa(paths, "conversa", {"biblioteca": lib["id"]})["mensagens"] == [{"id": 1}]
    finally:
        trava.release()
