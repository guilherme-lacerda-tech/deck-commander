"""Catálogo próprio de biblioteca Telegram autorizada: cadastro único, importação automática, sem hash por jogo."""
import hashlib
import json
from pathlib import Path

import pytest

from dc import bibliotecas as B, catalogo_downloads as CD, play, telegram_catalogo as TC, telegram_entregas as TE
from dc import telegram_inventario as TI
from dc.paths import get_paths

ROM = b"NES\x1a" + bytes(12) + b"jogo do meu bot"
SHA = hashlib.sha256(ROM).hexdigest()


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
    cat = tmp_path / "built-in.json"
    cat.write_text(json.dumps({"version": 1, "games": []}))  # catálogo incorporado VAZIO e nada do retrobrews
    monkeypatch.setattr(CD, "DEFAULT_CATALOG", cat)
    monkeypatch.setattr(CD, "iniciar", lambda p: None)
    lib = B.salvar(paths, {"nome": "Meu bot", "tipo": "telegram", "conversa": "123456789", "plataforma": "nes"})
    return paths, lib


def jogo(**kw):
    return {"id": "meu-jogo", "titulo": "Meu Jogo", "console": "nes", "filename": "Meu Jogo.nes", "size": len(ROM),
            "sha256": SHA, "license": "Distribuição permitida pelo autor", "source_url": "https://exemplo.org/meu-jogo"} | kw


def documento(*games, **topo):
    return json.dumps({"formato": "dc-catalogo", "version": 1, "games": list(games)} | topo).encode()


def bot_falso(paths, raw, ok=True):
    """Stand-in do subprocesso Telethon: grava o documento como a sessão faria."""
    chamadas = []

    def telegram(p, op, dados, timeout=90):
        chamadas.append((op, dados))
        if ok:
            TI.recebido_path(p, dados["id"]).write_bytes(raw)
        return {"ok": ok, "erro": None if ok else "bot fora do ar"}
    return telegram, chamadas


def cadastrar(paths, lib, monkeypatch, raw):
    tel, chamadas = bot_falso(paths, raw)
    monkeypatch.setattr(B, "telegram", tel)
    r = TE.post_entregas(paths, {"acao": "salvar_distribuidor", "distribuidor": {
        "id": "meubot", "biblioteca": lib["id"], "conversa": "123456789", "comando_modelo": "/get {catalogo_id}",
        "comando_catalogo": "/catalogo"}})
    return r, chamadas


def test_cadastro_unico_importa_o_catalogo_da_fonte_sem_catalogo_incorporado(ctx, monkeypatch):
    paths, lib = ctx
    r, chamadas = cadastrar(paths, lib, monkeypatch, documento(jogo(), jogo(id="outro", titulo="Outro",
                                                                            filename="Outro.nes", sha256="b" * 64)))
    assert r["ok"], r
    assert r["importacao"] == {"ok": True, "total": 2, "recusados": 0}
    assert chamadas == [("catalogo_distribuidor", {"id": "meubot"})]
    assert r["distribuidores"][0]["catalogo"]["total"] == 2
    fonte, item = TC.resolver(paths, "meubot.meu-jogo")
    assert fonte["comando"] == "/get meu-jogo" and item["sha256"] == SHA and item["size"] == len(ROM)
    assert CD.item_por_id(paths, "meu-jogo") is None  # não entra no catálogo HTTP: só pelo transporte do bot


def test_documento_invalido_ou_itens_ruins_sao_recusados_e_o_resto_entra(ctx, monkeypatch):
    paths, lib = ctx
    ruins = [jogo(id="snes", console="snes", filename="x.sfc"), jogo(id="zip", filename="x.zip"),
             jogo(id="semlic", license=""), jogo(id="http", source_url="http://x"), jogo(id="hash", sha256="xyz"),
             jogo(id="caminho", filename="../x.nes"), jogo(id="extra", url="https://outro"), jogo()]
    r, _ = cadastrar(paths, lib, monkeypatch, documento(*ruins, jogo(id="meu-jogo-2")))
    assert r["importacao"]["total"] == 1 and r["importacao"]["recusados"] == 8  # repetido também conta
    with pytest.raises(ValueError):
        TI.validar_documento(b"nao e json", lib)
    with pytest.raises(ValueError):
        TI.validar_documento(json.dumps({"formato": "outro", "version": 1, "games": []}).encode(), lib)
    with pytest.raises(ValueError):
        TI.validar_documento(b"x" * (TI.MAX_DOC + 1), lib)


def test_fonte_fora_do_ar_mantem_o_inventario_e_avisa(ctx, monkeypatch):
    paths, lib = ctx
    cadastrar(paths, lib, monkeypatch, documento(jogo()))
    tel, _ = bot_falso(paths, b"", ok=False)
    r = TI.importar(paths, "meubot", telegram=tel)
    assert r["ok"] is False and r["mantidos"] == 1
    assert TC.resolver(paths, "meubot.meu-jogo")[1]["sha256"] == SHA
    assert TE.get_entregas(paths)["distribuidores"][0]["catalogo"]["erro"] == "bot fora do ar"


def test_cadastro_alterado_ou_inventario_mexido_nao_vale(ctx, monkeypatch):
    paths, lib = ctx
    cadastrar(paths, lib, monkeypatch, documento(jogo()))
    arq = TI._arq(paths, "meubot")
    d = json.loads(arq.read_text("utf-8"))
    d["games"][0]["filename"] = "../fora.nes"
    arq.write_text(json.dumps(d), "utf-8")
    with pytest.raises(ValueError):
        TC.resolver(paths, "meubot.meu-jogo")
    cadastrar(paths, lib, monkeypatch, documento(jogo()))  # reimporta
    cfg = paths.config / "telegram-catalog-transport.json"
    c = json.loads(cfg.read_text("utf-8"))
    c["distribuidores"][0]["comando_catalogo"] = "/outro"  # cadastro mudou: inventário antigo não vale
    cfg.write_text(json.dumps(c), "utf-8")
    with pytest.raises(ValueError):
        TC.resolver(paths, "meubot.meu-jogo")


def test_pesquisa_da_biblioteca_usa_o_catalogo_proprio_e_oferece_a_edicao(ctx, monkeypatch):
    paths, lib = ctx
    cadastrar(paths, lib, monkeypatch, documento(jogo(aliases=["Jogo do Bot"])))
    monkeypatch.setattr(B, "telegram", lambda *a, **k: pytest.fail("não deveria mandar pesquisa ao bot"))
    r = B.pesquisar_em(paths, B.obter(paths, lib["id"]), "meu", usar_cache=False)
    assert r["ok"] and [x["titulo"] for x in r["itens"]] == ["Meu Jogo"]
    [o] = r["itens"][0]["telegram_verificado"]
    assert o["id"] == "meubot.meu-jogo" and o["fingerprint"]
    c = play.preparar_download(paths, {"telegram_verificado_id": o["id"], "fingerprint": o["fingerprint"]},
                               "Meu Jogo", "nes")
    assert c["ok"], c
    assert c["confirmacao"]["origem"] == "Telegram: Meu bot"


def test_descritor_do_bot_confere_nome_tamanho_e_pecas_contra_o_catalogo_da_fonte(ctx, monkeypatch):
    paths, lib = ctx
    cadastrar(paths, lib, monkeypatch, documento(jogo()))
    fonte, item = TC.resolver(paths, "meubot.meu-jogo")
    info = {b"name": b"Meu Jogo.nes", b"length": len(ROM), b"piece length": 16384, b"pieces": hashlib.sha1(ROM).digest()}
    assert TC.validar_descritor(bencode({b"info": info}), fonte, item) == hashlib.sha1(bencode(info)).hexdigest()
    with pytest.raises(ValueError):
        TC.validar_descritor(bencode({b"info": {**info, b"name": b"Outro.nes"}}), fonte, item)


def test_importacao_diaria_automatica_e_distribuidor_antigo_continua(ctx, monkeypatch):
    paths, lib = ctx
    cadastrar(paths, lib, monkeypatch, documento(jogo()))
    tel, chamadas = bot_falso(paths, documento(jogo(), jogo(id="novo", titulo="Novo", filename="Novo.nes",
                                                             sha256="c" * 64)))
    assert TI.importar_se_preciso(paths, telegram=tel) == {}  # importado agora há pouco
    assert TI.importar_se_preciso(paths, horas=0, telegram=tel)["meubot"]["total"] == 2
    assert len(chamadas) == 1
    # distribuidor sem catálogo próprio continua exigindo edição autorizada do Commander
    r = TE.post_entregas(paths, {"acao": "salvar_distribuidor", "distribuidor": {
        "id": "velho", "biblioteca": lib["id"], "conversa": "123456789", "comando_modelo": "/get {catalogo_id}"}})
    assert not r["ok"] and "comando do catálogo" in r["erro"]
    ruim = TE.post_entregas(paths, {"acao": "salvar_distribuidor", "distribuidor": {
        "id": "x", "biblioteca": lib["id"], "conversa": "123456789", "comando_modelo": "/get {catalogo_id}",
        "comando_catalogo": "rm -rf"}})
    assert not ruim["ok"]
