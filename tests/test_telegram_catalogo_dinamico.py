"""Teste offline com um bot fictício de distribuição de conteúdo CC0."""
import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from dc import telegram_catalogo as TC, telegram_fontes as TG
from test_telegram_catalogo_revisao import ctx, prepare


def configurar(ctx, **changes):
    paths, item, lib, source, payload, raw, cfg = ctx
    entry = {k: v for k, v in source.items() if k != "mensagem"}
    entry.update(modo="bot", comando="/obter_fixture")
    entry.update(changes)
    cfg.write_text(json.dumps({"version": 1, "entregas": [entry]}))
    return entry


def test_modo_bot_sem_id_de_mensagem(ctx):
    entry = configurar(ctx)
    paths, item, lib, *_ = ctx
    resolved, trusted = TC.resolver(paths, entry["id"])
    assert trusted == item
    assert "mensagem" not in resolved
    assert TC.ofertas(paths, lib, {"titulo": item["titulo"], "plataforma": "nes"})[0]["id"] == entry["id"]
    assert prepare(ctx)["ok"]


@pytest.mark.parametrize("changes", [
    {"catalogo_id": "nao-verificado"},
    {"comando": "/obter_fixture\n/outro"},
    {"mensagem": 2},
    {"modo": "arbitrario"},
    {"conversa": "999999"},
    {"torrent_sha256": "invalido"},
])
def test_recusa_configuracao_invalida(ctx, changes):
    entry = configurar(ctx, **changes)
    with pytest.raises(ValueError):
        TC.resolver(ctx[0], entry["id"])


def test_alteracao_de_comando_invalida_confirmacao(ctx):
    entry = configurar(ctx)
    paths = ctx[0]
    approved = TC.fingerprint(TC.resolver(paths, entry["id"])[0])
    configurar(ctx, comando="/outro_fixture")
    assert not TC.agendar(paths, entry["id"], approved)["ok"]


def test_bot_recebe_comando_e_valida_descritor_sem_mensagem_fixa(ctx, monkeypatch):
    entry = configurar(ctx)
    paths, item, lib, source, payload, raw, cfg = ctx
    peer = SimpleNamespace(bot=True, id=int(entry["conversa"]))
    seen = []
    def msg(id, data, sender=None):
        return SimpleNamespace(id=id, out=False, document=True,
                               sender_id=peer.id if sender is None else sender,
                               file=SimpleNamespace(size=len(data)), data=data)
    class RPCError(Exception):
        pass
    class FloodWaitError(RPCError):
        pass
    class CLI:
        async def connect(self): pass
        async def disconnect(self): pass
        async def is_user_authorized(self): return True
        async def get_entity(self, ident):
            assert ident == peer.id
            return peer
        async def send_message(self, entity, command):
            assert entity == peer
            seen.append(("send", command))
            return SimpleNamespace(id=50)
        async def get_messages(self, entity, *, min_id, limit):
            assert min_id == 50 and limit == 20
            return [msg(49, raw), msg(51, raw, 42),
                    msg(52, raw + b"x"), msg(53, raw)]
        async def download_media(self, m, *, file):
            seen.append(("read", m.id))
            Path(file).write_bytes(m.data)
    monkeypatch.setitem(sys.modules, "telethon", SimpleNamespace(errors=SimpleNamespace(
        RPCError=RPCError, FloodWaitError=FloodWaitError)))
    monkeypatch.setattr(TG, "_cliente", lambda p: CLI())
    # Nenhum parâmetro enviado pela interface pode substituir o comando cadastrado.
    result = asyncio.run(TG._executar(paths, "documento_verificado", {
        "id": entry["id"], "comando": "/nao_usar", "mensagem": 49}))
    assert result["ok"]
    assert seen == [("send", "/obter_fixture"), ("read", 52), ("read", 53)]
    assert TC.descritor_path(paths, entry).read_bytes() == raw


def test_nao_envia_comando_para_entidade_diferente(ctx):
    entry = configurar(ctx)
    paths, item, *_ = ctx
    class CLI:
        async def send_message(self, *args):
            pytest.fail("não deve enviar")
    for entity in [SimpleNamespace(bot=False, id=int(entry["conversa"])),
                   SimpleNamespace(bot=True, id=42)]:
        with pytest.raises(ValueError):
            asyncio.run(TG._entrega_dinamica(CLI(), entity, entry, item,
                                            TC.descritor_path(paths, entry)))


def test_descritor_invalido_nao_entra_no_cache(ctx):
    entry = configurar(ctx)
    paths, item, lib, source, payload, raw, cfg = ctx
    entity = SimpleNamespace(bot=True, id=int(entry["conversa"]))
    class CLI:
        async def send_message(self, *args):
            return SimpleNamespace(id=1)
        async def get_messages(self, *args, **kwargs):
            return [SimpleNamespace(id=i, out=False, document=True, sender_id=entity.id,
                     file=SimpleNamespace(size=len(raw))) for i in range(2, 10)]
        async def download_media(self, m, *, file):
            Path(file).write_bytes(b"x" * len(raw))
    target = TC.descritor_path(paths, entry)
    assert not asyncio.run(TG._entrega_dinamica(CLI(), entity, entry, item, target))
    assert not target.exists()
