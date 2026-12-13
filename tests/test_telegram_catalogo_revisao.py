"""Integração offline; nenhum bot real, torrent comercial ou rede externa."""
import concurrent.futures
import hashlib
import json
from pathlib import Path

import pytest

from dc import bibliotecas as B, catalogo_downloads as CD, play, telegram_catalogo as TC, syncer, ops
from dc.paths import get_paths
from dc.store import Store
from dc.qbt import Qbt


def bencode(v):
    if isinstance(v, bytes):
        return str(len(v)).encode() + b":" + v
    if isinstance(v, int):
        return b"i" + str(v).encode() + b"e"
    if isinstance(v, dict):
        return b"d" + b"".join(bencode(k) + bencode(v[k]) for k in sorted(v)) + b"e"
    raise TypeError


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    monkeypatch.setenv("DC_ROOT", str(tmp_path))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    paths = get_paths().ensure()
    (paths.config / "deck.json").write_text(json.dumps({"roms_root": str(tmp_path / "roms"),
                                                         "downloads_root": str(tmp_path / "downloads")}))
    payload = b"NES\x1a" + bytes(12) + b"fixture CC0"
    item = {"id": "fixture-nes", "titulo": "Fixture Livre", "filename": "fixture.nes", "console": "nes",
            "url": "https://example.invalid/fixture.nes", "size": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(), "license": "CC0-1.0",
            "source_url": "https://example.invalid/license"}
    cat = tmp_path / "built-in-test.json"
    cat.write_text(json.dumps({"version": 1, "games": [item]}))
    monkeypatch.setattr(CD, "DEFAULT_CATALOG", cat)
    monkeypatch.setattr(CD, "iniciar", lambda p: None)
    lib = B.salvar(paths, {"nome": "Bot de testes próprios", "tipo": "telegram",
                           "conversa": "123456789", "plataforma": "nes"})
    info = {b"name": b"fixture.nes", b"length": len(payload), b"piece length": 16384,
            b"pieces": hashlib.sha1(payload).digest()}
    raw = bencode({b"info": info})
    source = {"id": "fixture-entrega", "biblioteca": lib["id"], "conversa": lib["conversa"],
              "mensagem": 9, "catalogo_id": item["id"],
              "torrent_sha256": hashlib.sha256(raw).hexdigest(),
              "info_sha1": hashlib.sha1(bencode(info)).hexdigest()}
    cfg = paths.config / "telegram-catalog-transport.json"
    cfg.write_text(json.dumps({"version": 1, "entregas": [source]}))
    return paths, item, lib, source, payload, raw, cfg


def prepare(ctx):
    paths, item, *_ = ctx
    fp = TC.fingerprint(TC.resolver(paths, "fixture-entrega")[0])
    return play.acao(paths, {"acao": "preparar_download", "telegram_verificado_id": "fixture-entrega",
                            "titulo": item["titulo"], "console": "nes", "fingerprint": fp})


def test_confirmacao_consumida_uma_vez_em_concorrencia(ctx):
    paths, item, lib, source, *_ = ctx
    prepared = prepare(ctx)
    assert prepared["ok"] and prepared["confirmacao"]["origem"].startswith("Telegram:")
    pedido = prepared["confirmacao"]["pedido"]
    def approve(_):
        return play.acao(paths, {"acao": "aprovar_download", "pedido": pedido,
                                "telegram_verificado_id": "outro", "destino": "pc"})
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(approve, range(8)))
    assert sum(r["ok"] for r in results) == 1
    store = Store(paths.db)
    try:
        downloads = [o for o in store.list() if o.type == CD.TYPE]
        entregas = [o for o in store.list() if o.type == "entrega_destino"]
        op = downloads[0]
        assert len(downloads) == 1
        assert op.params["telegram_id"] == source["id"]
        # o destino escolhido na aprovação fica registrado numa única entrega ligada ao download
        assert len(entregas) == 1 and entregas[0].params["destino"] == "pc"
        assert entregas[0].params["origem_op"] == op.id
    finally:
        store.close()


def test_alteracao_apos_confirmacao_recusada(ctx):
    paths, item, lib, source, payload, raw, cfg = ctx
    pending = prepare(ctx)["confirmacao"]["pedido"]
    source["mensagem"] += 1
    cfg.write_text(json.dumps({"version": 1, "entregas": [source]}))
    assert not play.acao(paths, {"acao": "aprovar_download", "pedido": pending})["ok"]


def test_oferta_exata_e_sem_liberacao_geral(ctx):
    paths, item, lib, source, *_ = ctx
    entries = [{"titulo": item["titulo"], "plataforma": "nes"}, {"titulo": "Outro", "plataforma": "nes"}]
    B._atualizar_disponibilidade(paths, lib, entries)
    assert not entries[0]["aquisicao"]
    assert entries[0]["telegram_verificado"][0]["id"] == source["id"]
    assert not entries[1]["telegram_verificado"]
    assert not play.acao(paths, {"acao": "baixar_biblioteca", "oferta": {"biblioteca": lib["id"],
                                                                  "titulo": "Outro", "aquisicao": True}})["ok"]
    assert not play.acao(paths, {"acao": "baixar_telegram_verificado",
                                "telegram_verificado_id": source["id"]})["ok"]


def test_desativar_fonte_invalida_confirmacao(ctx):
    paths, item, lib, source, payload, raw, cfg = ctx
    pending = prepare(ctx)["confirmacao"]["pedido"]
    cfg.unlink()
    assert not play.acao(paths, {"acao": "aprovar_download", "pedido": pending})["ok"]


def test_descritor_adulterado(ctx):
    paths, item, lib, source, payload, raw, cfg = ctx
    TC.validar_descritor(raw, source, item)
    with pytest.raises(ValueError):
        TC.validar_descritor(raw + b"x", source, item)
    other = {**item, "filename": "outro.nes"}
    with pytest.raises(ValueError):
        TC.validar_descritor(raw, source, other)


class FakeQbt:
    def __init__(self):
        self.rows = []
        self.added = []
        self.paused = []
    def torrents(self, category=None, tag="deck-commander"):
        return [x for x in self.rows if tag in x["tags"]]
    def add_file(self, data, filename, category, save_path, extra_tags="", *, managed=True):
        assert not managed and extra_tags == TC.TAG
        self.added.append((data, Path(save_path)))
    def pause(self, ids):
        self.paused.extend(ids)


def transport(ctx, monkeypatch):
    paths, item, lib, source, payload, raw, cfg = ctx
    q = FakeQbt()
    calls = []
    def telegram(p, op, data, timeout):
        assert op == "documento_verificado" and data == {"id": source["id"]}
        calls.append(op)
        TC.descritor_path(p, source).write_bytes(raw)
        return {"ok": True}
    monkeypatch.setattr(B, "telegram", telegram)
    monkeypatch.setattr(Qbt, "from_paths", lambda p: q)
    monkeypatch.setattr(CD, "_download", lambda *a: pytest.fail("fallback HTTPS não permitido"))
    return q, calls


def test_fila_telegram_quarentena_e_instalacao(ctx, monkeypatch):
    paths, item, lib, source, payload, raw, cfg = ctx
    q, calls = transport(ctx, monkeypatch)
    pending = prepare(ctx)["confirmacao"]["pedido"]
    response = play.acao(paths, {"acao": "aprovar_download", "pedido": pending})
    assert response["ok"]
    store = Store(paths.db)
    try:
        op_id = response["operacao"]
        CD.run_pending(paths, store)
        op = store.get(op_id)
        assert op.state == "pending"
        assert json.loads(op.result)["phase"] == "waiting_torrent"
        assert calls == ["documento_verificado"] and len(q.added) == 1
        assert not (paths.config.parent.parent / "roms").exists()
        target = q.added[0][1] / item["filename"]
        target.write_bytes(payload)
        q.rows.append({"hash": source["info_sha1"], "tags": TC.TAG, "progress": 1,
                       "state": "uploading", "content_path": str(target)})
        # Mesmo worker oficial valida e instala; Steam e tradução são simuladas.
        monkeypatch.setattr(ops, "game_running", lambda: True)
        store.conn.execute("UPDATE operations SET finished_at=NULL WHERE id=?", (op_id,))
        CD.run_pending(paths, store)
        op = store.get(op_id)
        result = json.loads(op.result)
        assert result["phase"] == "waiting_game"
        assert Path(result["files"][0]).read_bytes() == payload
        assert result["sha256"] == item["sha256"]
        assert len(q.added) == 1 and len(calls) == 1
    finally:
        store.close()


def test_payload_adulterado_nunca_instala(ctx, monkeypatch):
    paths, item, lib, source, payload, raw, cfg = ctx
    q, calls = transport(ctx, monkeypatch)
    fp = TC.fingerprint(source)
    assert TC.baixar(paths, source["id"], item, fp) is None
    target = q.added[0][1] / item["filename"]
    target.write_bytes(b"X" * len(payload))
    q.rows.append({"hash": source["info_sha1"], "tags": TC.TAG, "progress": 1,
                   "state": "uploading", "content_path": str(target)})
    with pytest.raises(ValueError):
        TC.baixar(paths, source["id"], item, fp)
    assert q.paused == [source["info_sha1"]]
    assert not (paths.config.parent.parent / "roms").exists()


def test_cliente_telegram_le_apenas_documento_identificado(ctx, monkeypatch):
    import asyncio
    import sys
    from types import SimpleNamespace
    from dc import telegram_fontes as TG

    paths, item, lib, source, payload, raw, cfg = ctx
    calls = []
    class RPCError(Exception):
        pass
    class FloodWaitError(RPCError):
        pass
    class CLI:
        async def connect(self):
            pass
        async def disconnect(self):
            pass
        async def is_user_authorized(self):
            return True
        async def get_entity(self, peer):
            assert peer == int(source["conversa"])
            return SimpleNamespace(bot=True)
        async def get_messages(self, entity, *, ids):
            assert ids == source["mensagem"]
            calls.append(ids)
            return SimpleNamespace(document=True, file=SimpleNamespace(size=len(raw)))
        async def download_media(self, msg, *, file):
            Path(file).write_bytes(raw)
        async def send_message(self, *args):
            pytest.fail("não deve enviar comandos")
    monkeypatch.setitem(sys.modules, "telethon", SimpleNamespace(errors=SimpleNamespace(
        RPCError=RPCError, FloodWaitError=FloodWaitError)))
    monkeypatch.setattr(TG, "_cliente", lambda p: CLI())
    result = asyncio.run(TG._executar(paths, "documento_verificado", {"id": source["id"]}))
    assert result["ok"] and calls == [source["mensagem"]]
    assert TC.descritor_path(paths, source).read_bytes() == raw


def test_confirmacao_expirada_nao_agenda(ctx, monkeypatch):
    paths, *_ = ctx
    pending = prepare(ctx)["confirmacao"]["pedido"]
    now = play.time.time()
    monkeypatch.setattr(play.time, "time", lambda: now + play.PENDENTE_S + 1)
    assert not play.acao(paths, {"acao": "aprovar_download", "pedido": pending})["ok"]


def test_qbt_multipart_sem_tag_do_syncer(monkeypatch):
    import io
    q = Qbt()
    captured = []
    def open_request(req):
        captured.append(req.data)
        return io.BytesIO(b"Ok.")
    monkeypatch.setattr(q, "_open", open_request)
    q.add_file(b"de", "fixture.torrent", "", "/tmp/fixture", extra_tags=TC.TAG, managed=False)
    assert b"dc-telegram-verificado" in captured[0]
    assert b"deck-commander" not in captured[0]
    q.add_file(b"de", "fixture.torrent", "nes", "/tmp/fixture")
    assert b"deck-commander" in captured[1]
