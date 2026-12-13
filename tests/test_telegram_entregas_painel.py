"""Testes exclusivamente offline com catálogo CC0 fictício."""
import json
import concurrent.futures
from dc import telegram_catalogo as TC, telegram_entregas as TE, commander_web as W, play
from test_telegram_catalogo_revisao import ctx

def test_create_edit_delete(ctx):
    paths,item,lib,source,payload,raw,cfg=ctx
    assert TE.post_entregas(paths,{"acao":"remover","id":source["id"]})["ok"]
    data={"acao":"salvar","entrega":source,"id_original":None}
    assert TE.post_entregas(paths,data)["ok"]
    assert not TE.post_entregas(paths,data)["ok"]
    assert TE.post_entregas(paths,{**data,"id_original":source["id"]})["ok"]
    assert not TE.post_entregas(paths,{**data,"id_original":"outro"})["ok"]
    assert TE.get_entregas(paths)["entregas"][0]["id"]==source["id"]

def test_candidate_invalid_not_written(ctx):
    paths,item,lib,source,payload,raw,cfg=ctx
    before=cfg.read_bytes()
    for change in ({"catalogo_id":"desconhecido"},{"conversa":"999999"},{"torrent_sha256":"x"},{"mensagem":1.5}):
        r=TE.post_entregas(paths,{"acao":"salvar","id_original":source["id"],"entrega":{**source,**change}})
        assert not r["ok"]
        assert cfg.read_bytes()==before

def test_routes(ctx):
    paths=ctx[0]
    status,r=W.bibliotecas_web(paths,"GET","/v1/web/telegram/entregas",{}, {})
    assert status==200 and r["ok"]
    assert W.bibliotecas_web(paths,"DELETE","/v1/web/telegram/entregas",{}, {})[0]==405

def test_fingerprint_required(ctx):
    paths,item,*_=ctx
    body={"acao":"preparar_download","telegram_verificado_id":"fixture-entrega","titulo":item["titulo"],"console":"nes"}
    assert not play.acao(paths,body)["ok"]
    assert not play.acao(paths,{**body,"fingerprint":"errado"})["ok"]
    fp=TC.fingerprint(TC.resolver(paths,"fixture-entrega")[0])
    assert play.acao(paths,{**body,"fingerprint":fp})["ok"]

def test_waiting_does_not_consume_retry_budget(ctx):
    from dc import catalogo_downloads as CD
    from dc.store import Store
    paths,item,*_=ctx
    store=Store(paths.db)
    try:
        oid=store.enqueue(CD.TYPE,{"item":item})
        for _ in range(5):
            assert store.claim(oid) is not None
            CD._defer(store,oid,{"phase":"waiting_torrent"})
            assert store.get(oid).state=="pending"
        assert store.claim(oid).attempts==1
    finally:
        store.close()
