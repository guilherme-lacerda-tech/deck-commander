"""Acervo autorizado servido pelo bot do Commander: torrent v1 com web seed aceito pelo receptor, arquivo direto
aceito só com o SHA-256 do catálogo, cadastro idempotente."""
import hashlib
import json
from pathlib import Path

import pytest

from dc import bibliotecas as B, catalogo_downloads as CD, telegram_catalogo as TC, telegram_distribuidor as TD
from dc.paths import get_paths

CONTEUDO = b"homebrew de teste " * 5000
ITEM = {"id": "rb-gba-teste", "titulo": "Teste Livre", "filename": "teste.gba", "console": "gba",
        "url": "https://exemplo.invalid/teste.gba", "sha256": hashlib.sha256(CONTEUDO).hexdigest(),
        "license": "domínio público", "source_url": "https://exemplo.invalid/", "size": len(CONTEUDO)}


@pytest.fixture
def paths(tmp_path, monkeypatch):
    monkeypatch.setenv("DC_ROOT", str(tmp_path))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    p = get_paths().ensure()
    monkeypatch.setattr(CD, "autorizados", lambda _p: {ITEM["id"]: dict(ITEM)})
    arq = tmp_path / "teste.gba"
    arq.write_bytes(CONTEUDO)
    monkeypatch.setattr(CD, "_download", lambda _p, _i: arq)
    return p


def test_acervo_lista_so_autorizados_no_formato_lido_pela_biblioteca(paths):
    txt = TD.acervo(paths, "teste")
    f = {**B.FORMATO_PADRAO, "entrada": TD.ENTRADA, "ignorar": TD.SO_ACERVO}
    itens = B.interpretar([{"id": 1, "texto": txt}, {"id": 2, "texto": "aviso qualquer do bot"}], f, None)
    assert [(i["titulo"], i["plataforma"]) for i in itens] == [("Teste Livre", "gba")]
    assert "Nenhum" in TD.acervo(paths, "god of war")


def test_torrent_gerado_passa_no_validador_do_receptor(paths):
    nome, dados, _ = TD.documento(paths, ITEM["id"])
    fonte = {"torrent_sha256": None, "info_sha1": None}
    infohash = TC.validar_descritor(dados, fonte, ITEM)
    assert nome.endswith(".torrent") and len(infohash) == 40 and b"url-list" in dados


def test_arquivo_direto_so_com_hash_do_catalogo(paths):
    nome, dados, _ = TD.documento(paths, ITEM["id"], "arquivo")
    assert nome == "teste.gba" and dados == CONTEUDO
    with pytest.raises(ValueError):
        TD.documento(paths, "comercial-qualquer", "arquivo")
    with pytest.raises(ValueError):
        TD.documento(paths, "../etc", "arquivo")


def test_payload_recebido_corrompido_e_descartado(paths):
    fonte = {"id": "x.y", "biblioteca": "b", "conversa": "12345", "modo": "bot", "comando": "/distribuirarq y",
             "catalogo_id": "y", "torrent_sha256": None, "info_sha1": None}
    alvo = TC.payload_path(paths, fonte, ITEM)
    alvo.parent.mkdir(parents=True)
    alvo.write_bytes(CONTEUDO[:-1] + b"X")
    assert TC._payload_ok(paths, fonte, ITEM) is None and not alvo.exists()
    alvo.write_bytes(CONTEUDO)
    assert TC._payload_ok(paths, fonte, ITEM) == alvo


def test_configurar_e_idempotente_e_distribuidor_resolve_qualquer_plataforma(paths):
    r1 = TD.configurar(paths, "1234567")
    r2 = TD.configurar(paths, "1234567")
    assert r1 == r2 and len([b for b in B.listar(paths) if b.get("conversa") == "1234567"]) == 1
    dados = json.loads((paths.config / "telegram-catalog-transport.json").read_text("utf-8"))
    assert [d["id"] for d in dados["distribuidores"]] == [TD.ID_TORRENT, TD.ID_ARQUIVO]
    fonte, item = TC.resolver(paths, f"{TD.ID_ARQUIVO}.{ITEM['id']}")
    assert fonte["comando"] == "/distribuirarq rb-gba-teste" and item["console"] == "gba"
