"""Regressões de aquisição verificada, sem contas reais, bots reais ou rede externa."""
import hashlib
import json
from pathlib import Path

import pytest

from dc import bibliotecas as B, catalogo_downloads as CD, play
from dc.paths import get_paths
from dc.store import Store


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    monkeypatch.setenv("DC_ROOT", str(tmp_path))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    paths = get_paths().ensure()
    payload = b"NES\x1a" + bytes(12) + b"synthetic"
    item = {"id": "example-test", "titulo": "Demo Livre", "filename": "demo.nes", "console": "nes",
            "url": "https://example.invalid/demo.nes", "size": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(), "license": "CC0-1.0",
            "source_url": "https://example.invalid/license"}
    (paths.config / "download-catalog.json").write_text(json.dumps({"version": 1, "games": [item]}))
    monkeypatch.setattr(CD, "iniciar", lambda p: None)
    monkeypatch.setattr(B, "telegram", lambda *a, **kw: pytest.fail("Telegram não deve ser acionado"))
    return paths, item


def test_titulo_com_ano_e_tamanho_preserva_edicoes():
    texto = ("Torrents encontrados: 2\nDemo [2020][42.98 GB]\n/download101 /cover101\n"
             "Demo [2020][43.18 GB]\n/download102 /cover102")
    # padrão que ficou salvo nas bibliotecas antes de 12/12 (sem colchete no título): migra para o atual
    antigo = B._ENTRADA_12_12.replace(r"(?P<titulo>[^\n]+?)", r"(?P<titulo>[^\n\[]+?)", 1)
    for formato in ({}, {"entrada": antigo}):
        itens = B.interpretar([{"id": 1, "texto": texto}], formato, "nes")
        assert [(i["titulo"], i["tamanho"], i["id_fonte"]) for i in itens] == [
            ("Demo [2020]", "42.98 GB", "101"), ("Demo [2020]", "43.18 GB", "102")]


def test_cabecalho_nao_vira_jogo():
    assert B.interpretar([{"id": 1, "texto": "Torrents encontrados: 0"}], {}, "nes") == []


def test_homebrew_agenda_fila_real_e_deduplica(ctx):
    paths, item = ctx
    lib = B.salvar(paths, {"nome": "Demo", "tipo": "homebrew", "plataforma": "nes"})
    oferta = B.pesquisar_em(paths, lib, "Demo Livre")["itens"][0]
    assert oferta["aquisicao"]
    acao = {"acao": "baixar_biblioteca", "oferta": oferta}
    r = play.acao(paths, acao)
    assert r["ok"] and r["estado"] == "pending"
    assert play.acao(paths, acao)["operacao"] == r["operacao"]
    store = Store(paths.db)
    try:
        assert store.get(r["operacao"]).params["item"] == item
        assert len(store.list()) == 1
    finally:
        store.close()


def test_alternativa_catalogo_independente_de_telegram(ctx, monkeypatch):
    paths, item = ctx
    lib = B.salvar(paths, {"nome": "Demo metadata", "tipo": "telegram", "conversa": "TesteBot", "plataforma": "nes"})
    monkeypatch.setitem(B.ADAPTADORES, "telegram", lambda *a: [
        {"titulo": "Demo Livre", "plataforma": "nes", "cmd_download": "/download123"},
        {"titulo": "Outro", "plataforma": "nes", "cmd_download": "/download124"}])
    itens = B.pesquisar_em(paths, lib, "demo")["itens"]
    assert not itens[0]["aquisicao"] and itens[0]["catalogo_verificado"][0]["id"] == item["id"]
    assert not itens[1]["catalogo_verificado"]
    r = play.acao(paths, {"acao": "baixar_catalogo_verificado", "catalogo_id": item["id"],
                          "titulo": item["titulo"], "console": "nes", "url": "https://evil.invalid/x",
                          "sha256": "0"*64})
    assert r["ok"]
    store = Store(paths.db)
    try:
        assert store.get(r["operacao"]).params["item"] == item
    finally:
        store.close()
    assert not play.acao(paths, {"acao": "baixar_catalogo_verificado", "catalogo_id": item["id"],
                                 "titulo": item["titulo"], "console": "snes"})["ok"]


def test_fonte_descoberta_nao_reporta_sucesso_nem_instala_emulador(ctx, monkeypatch):
    paths, _ = ctx
    lib = B.salvar(paths, {"nome": "Demo", "tipo": "telegram", "conversa": "TesteBot", "plataforma": "nes"})
    monkeypatch.setattr(play, "_garantir_emulador", lambda *a: pytest.fail("efeito colateral"))
    r = play.acao(paths, {"acao": "baixar_biblioteca", "oferta": {"biblioteca": lib["id"], "titulo": "Demo",
                  "plataforma": "nes", "aquisicao": True, "cmd_download": "/download123"}})
    assert not r["ok"] and r["erro"] == B.MOTIVO_SEM_AQUISICAO
