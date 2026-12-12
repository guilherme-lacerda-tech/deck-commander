"""Bibliotecas e fontes (12/12): cadastro pelo dono, plataformas dinâmicas, interpretação determinista do Telegram."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from dc import bibliotecas as B
from dc import commander_web as W
from dc import plataformas as P


@pytest.fixture
def paths(tmp_path):
    p = SimpleNamespace(data=tmp_path / "data", state=tmp_path / "state", secrets=tmp_path / "secrets", config=tmp_path / "cfg")
    for d in (p.data, p.state, p.secrets, p.config):
        d.mkdir()
    return p


# respostas sintéticas no formato dos bots (um jogo por mensagem, botões Download/Cover, mensagem editada)
GOD = [{"id": 11, "texto": "🎮 God of War\nRegião: USA\nTamanho: 4.2 GB", "botoes": [{"texto": "⬇️ Download"}, {"texto": "🖼 Cover"}]},
       {"id": 12, "texto": "🎮 God of War II\nRegião: EUR\nTamanho: 7,9 GB", "botoes": [{"texto": "Download"}, {"texto": "Cover"}]},
       {"id": 12, "texto": "🎮 God of War II\nRegião: EUR\nTamanho: 7,9 GB\nVersão: 1.01", "botoes": [{"texto": "Download"}, {"texto": "Cover"}], "editada": True},
       {"id": 13, "texto": "Aguarde, procurando…"}]
RANK = "🔥 TOP 15 mais baixados da semana\n1. God of War II\n2. Shadow of the Colossus\n3) Okami"


def test_plataforma_base_personalizada_e_remocao(paths):
    ids = {p["id"] for p in P.todas(paths)}
    assert {"ps2", "nes", "vita", "a2600", "neogeo", "dos"} <= ids
    assert P.obter(paths, "ps2")["execucao"] == "emulacao" and P.obter(paths, "vita")["execucao"] == "catalogo"
    p = P.salvar(paths, "pico8", {"nome": "PICO-8", "extensoes": "p8, png", "categoria": "fantasia", "execucao": "catalogo"})
    assert p["extensoes"] == [".p8", ".png"] and p["personalizada"]
    assert P.remover(paths, "pico8") and P.obter(paths, "pico8") is None
    P.remover(paths, "vita")
    assert P.obter(paths, "vita") is None and P.restaurar(paths, "vita") and P.obter(paths, "vita")
    with pytest.raises(ValueError):
        P.salvar(paths, "X Y", {"nome": "x"})


def test_interpretacao_telegram_sintetica(paths):
    jogos = B.interpretar(GOD, B.FORMATO_PADRAO, "ps2")
    assert [j["titulo"] for j in jogos] == ["God of War", "God of War II"]  # "Aguarde" ignorado
    assert jogos[1]["versao"] == "1.01" and jogos[1]["regiao"] == "EUR"   # vale a versão editada
    assert jogos[0]["botao_download"] == 0 and jogos[0]["botao_cover"] == 1 and jogos[0]["plataforma"] == "ps2"
    assert B.interpretar(GOD, B.FORMATO_PADRAO, "ps2") == jogos            # determinista
    capa = B.interpretar_cover([{"id": 20, "texto": "God of War\nGênero: Ação\nSinopse: Kratos busca vingança.\n2005",
                                 "foto": "/tmp/x.jpg"}], B.FORMATO_PADRAO)
    assert capa["genero"] == "Ação" and capa["sinopse"].startswith("Kratos") and capa["foto"] == "/tmp/x.jpg"
    assert [x["titulo"] for x in B.interpretar_ranking(RANK, {})] == ["God of War II", "Shadow of the Colossus", "Okami"]
    assert B.interpretar_ranking("1. não é ranking", {}) == []


def test_cadastro_previa_export_sem_credencial(paths):
    b = W.bibliotecas_web(paths, "POST", "/v1/web/bibliotecas", {}, {"dados": {
        "nome": "PS2 Brasil", "tipo": "telegram", "conversa": "https://t.me/ExemploPS2Bot", "plataforma": "ps2",
        "comando_pesquisa": "/search {q}", "rankings": True}})[1]["biblioteca"]
    assert b["conversa"] == "ExemploPS2Bot" and b["formato"]["botao_cover"] and b["capacidades"]["rankings"]
    W.bibliotecas_web(paths, "POST", "/v1/web/bibliotecas", {}, {"dados": {"nome": "PS2 Outra", "tipo": "telegram",
                                                                        "conversa": "@OutroPS2Bot", "plataforma": "ps2"}})
    assert len(B.listar(paths)) == 2  # várias bibliotecas para a mesma plataforma
    pr = W.bibliotecas_web(paths, "POST", "/v1/web/bibliotecas", {}, {"acao": "previa", "plataforma": "ps2",
                                                                    "texto": "God of War\nTamanho: 4 GB\n---\nOkami"})[1]
    assert [j["titulo"] for j in pr["jogos"]] == ["God of War", "Okami"]
    (paths.secrets / "telegram-mtproto.json").write_text(json.dumps({"api_hash": "segredo123"}))
    exp = W.bibliotecas_web(paths, "POST", "/v1/web/bibliotecas", {}, {"acao": "exportar"})[1]["config"]
    assert "segredo123" not in json.dumps(exp) and len(exp["bibliotecas"]) == 2
    W.bibliotecas_web(paths, "POST", "/v1/web/bibliotecas", {}, {"acao": "desativar", "id": b["id"]})
    assert not B.obter(paths, b["id"])["ativa"]
    assert W.bibliotecas_web(paths, "POST", "/v1/web/bibliotecas", {}, {"acao": "remover", "id": b["id"]})[1]["ok"]
    assert W.bibliotecas_web(paths, "POST", "/v1/web/bibliotecas", {}, {"dados": {"nome": "x", "tipo": "telegram",
                                                                               "conversa": "a b"}})[0] == 400
    assert W.bibliotecas_web(paths, "POST", "/v1/web/bibliotecas", {}, {"dados": {"nome": "x", "tipo": "pasta",
                                                                               "plataforma": "inexistente"}})[0] == 400


def test_pesquisa_unificada_pasta_e_catalogo_sem_misturar_plataformas(paths, tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    pasta = tmp_path / "roms"
    pasta.mkdir()
    (pasta / "God of War (USA).iso").write_bytes(b"x")
    cat = tmp_path / "cat.csv"
    cat.write_text("titulo,console,ano\nGod of War,psp,2008\nGod of War,ps2,2005\nOkami,ps2,2006\n", "utf-8")
    B.salvar(paths, {"nome": "Minha pasta", "tipo": "pasta", "caminho": str(pasta), "plataforma": "ps2"})
    B.salvar(paths, {"nome": "Catálogo CSV", "tipo": "catalogo_json", "caminho": str(cat)})
    B.salvar(paths, {"nome": "Desligada", "tipo": "pasta", "caminho": str(pasta), "ativa": False})
    r = W.bibliotecas_web(paths, "GET", "/v1/web/pesquisa", {"q": "god of war"}, {})[1]
    grupos = {(g["titulo"], g["plataforma"]): len(g["ofertas"]) for g in r["jogos"]}
    assert grupos == {("God of War", "ps2"): 2, ("God of War", "psp"): 1}
    assert len(r["fontes"]) == 2 and all(f["ok"] for f in r["fontes"].values())
    assert B.historico(paths)[0]["evento"] == "pesquisa"


def test_ranking_em_alta_e_novidades(paths):
    B.salvar(paths, {"nome": "PS2", "tipo": "telegram", "conversa": "ExemploPS2Bot", "plataforma": "ps2", "rankings": True})
    bid = B.listar(paths)[0]["id"]
    for i, txt in enumerate(["TOP 15\n1. Okami\n2. God of War II", "TOP 15\n1. God of War II\n2. Okami\n3. Ico"]):
        with B._rank_arq(paths).open("a", encoding="utf-8") as f:
            f.write(json.dumps({"biblioteca": bid, "plataforma": "ps2", "msg_id": i, "data": i, "coletado": i,
                                "itens": B.interpretar_ranking(txt, {})}) + "\n")
    r = B.rankings(paths, "ps2")
    assert [x["titulo"] for x in r["em_alta"]] == ["God of War II"] and [x["titulo"] for x in r["novidades"]] == ["Ico"]
    assert "não jogadores" in r["aviso"]


def test_pesquisa_do_play_inclui_bibliotecas_e_aquisicao_vai_para_pasta_do_console(paths, tmp_path, monkeypatch):
    from dc import busca
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    pasta = tmp_path / "minhas"
    pasta.mkdir()
    (pasta / "Okami (USA).iso").write_bytes(b"jogo")
    B.salvar(paths, {"nome": "Minha pasta", "tipo": "pasta", "caminho": str(pasta), "plataforma": "ps2"})
    assert "bibliotecas" in busca.config(paths)["provedores"]
    rs = busca._p_bibliotecas(paths, {"busca": "okami"})
    assert rs and rs[0]["acao"]["tipo"] == "copia" and rs[0]["biblioteca_nome"] == "Minha pasta"
    roms = tmp_path / "roms"
    monkeypatch.setattr(B, "_pasta_roms", lambda p, c: roms / c)
    feito = []
    monkeypatch.setattr(B, "_sincronizar", lambda: feito.append(1))
    import threading
    monkeypatch.setattr(threading, "Thread", lambda target, **k: type("T", (), {"start": lambda s: target()})())
    txt = B.adquirir(paths, rs[0]["acao"]["oferta"])
    assert "Copiando" in txt and (roms / "ps2" / "Okami (USA)" / "Okami (USA).iso").read_bytes() == b"jogo"
    assert (pasta / "Okami (USA).iso").exists() and feito  # original preservado; biblioteca sincronizada
    assert "copiado" in (paths.data / "procedencia-bibliotecas.jsonl").read_text("utf-8")


def test_escolher_conversa_preenche_tudo(paths, monkeypatch):
    assert B.adivinhar_plataforma(paths, "Jogos PS2 Brasil") == "ps2"
    assert B.adivinhar_plataforma(paths, "PlayStation 2 ISOs") == "ps2"
    assert B.adivinhar_plataforma(paths, "Game Boy Advance ROMs") == "gba"
    assert B.adivinhar_plataforma(paths, "Receitas da vovó") is None
    def tg(p, op, d=None, timeout=90):
        assert op == "sugerir" and d["conversa"] == "PS2BrasilBot"
        return {"ok": True, "titulo": "PS2 Brasil", "username": "PS2BrasilBot", "bot": True, "mensagens": GOD + [
            {"id": 30, "texto": RANK}]}
    monkeypatch.setattr(B, "telegram", tg)
    r = W.bibliotecas_web(paths, "POST", "/v1/web/telegram/sugerir", {}, {"conversa": "PS2BrasilBot"})[1]
    assert r["dados"]["plataforma"] == "ps2" and r["dados"]["conversa"] == "PS2BrasilBot" and r["dados"]["rankings"]
    assert "God of War" in [j["titulo"] for j in r["previa"]["jogos"]] and r["previa"]["ranking"]
    salvo = B.salvar(paths, r["dados"])  # aprovar = salvar o rascunho revisado
    assert salvo["plataforma"] == "ps2" and salvo["estado"] == "não testada"


def test_descobrir_propoe_com_plataforma_e_aprovar_em_lote(paths, monkeypatch):
    conversas = [{"id": "1", "username": "PS5TorrentBot", "titulo": "PS5 Torrent Library", "tipo": "bot"},
                 {"id": "2", "username": "N3DSLibBot", "titulo": "3DS Library", "tipo": "bot"},
                 {"id": "3", "username": "noticias", "titulo": "Canal de notícias", "tipo": "canal"}]
    def tg(p, op, d=None, timeout=90):
        if op == "conversas":
            return {"ok": True, "conversas": conversas}
        assert op == "amostras" and set(d["conversas"]) == {"PS5TorrentBot", "N3DSLibBot"}
        return {"ok": True, "amostras": {"PS5TorrentBot": [{"id": 1, "texto": RANK}]}}
    monkeypatch.setattr(B, "telegram", tg)
    r = W.bibliotecas_web(paths, "POST", "/v1/web/telegram/descobrir", {}, {})[1]
    assert {(c["titulo"], c["plataforma"], c["rankings"]) for c in r["candidatas"]} == {
        ("PS5 Torrent Library", "ps5", True), ("3DS Library", "3ds", False)}
    assert [c["titulo"] for c in r["outras"]] == ["Canal de notícias"]
    ok = W.bibliotecas_web(paths, "POST", "/v1/web/telegram/aprovar", {}, {"bibliotecas": [c["dados"] for c in r["candidatas"]]})[1]
    assert ok["salvas"] == 2 and len(B.listar(paths)) == 2
    assert W.bibliotecas_web(paths, "POST", "/v1/web/telegram/aprovar", {}, {"bibliotecas": [r["candidatas"][0]["dados"]]})[1]["salvas"] == 0


def test_play_procura_nas_bibliotecas_e_baixa_pela_oferta(paths, monkeypatch):
    from dc import api, play
    monkeypatch.setattr(B, "pesquisar", lambda p, t, pl=None, timeout=40: {"jogos": [{"titulo": "Devil Kings", "plataforma": "ps2",
        "ofertas": [{"biblioteca": "x1", "biblioteca_nome": "PS2 Library", "titulo": "Devil Kings", "botao_download": 0}]}], "fontes": {}})
    pedidos = []
    monkeypatch.setattr(B, "adquirir", lambda p, o, aviso=None: pedidos.append(o) or "Baixando Devil Kings.")
    monkeypatch.setattr(play, "_garantir_emulador", lambda c: "")
    cod, r = api.rotear(paths, "GET", "/v1/play/bibliotecas?q=devil+kings", None, "deck")
    assert cod == 200 and r["jogos"][0]["plataforma"] == "ps2"
    oferta = B.pesquisar(paths, "devil kings")["jogos"][0]["ofertas"][0]
    out = play.acao(paths, {"acao": "baixar_biblioteca", "oferta": dict(oferta), "console": "ps2", "ref": "busca:Devil Kings", "titulo": "Devil Kings"})
    assert out["ok"] and pedidos[0]["plataforma"] == "ps2"
    assert play.acao(paths, {"acao": "baixar_biblioteca", "oferta": {}, "ref": "x", "titulo": "y"})["ok"] is False
    assert {c["console"] for c in play._plataformas_escolha()} >= {"ps2", "psx", "psp"}


LISTA_REAL = ("\"download\" - baixar o torrent\n\"cover\" - informações sobre o torrent, idiomas de tradução e avaliação\n\n"
              "✅Torrents encontrados: 25✅\n\nGod Hand [1.46 GB]\n/download1680 /cover1680\n\n"
              "God of War II [7.95 GB]\n/download1728 /cover1728\n\nGod of War II, 2 [2.96 GB]\n/download2749 /cover2749\n\n"
              "God of War - Ascension [35.1 GB]\n/download9001 /cover9001\n\nNão sabe o que jogar? /recommended\n/donate")
RANK_REAL = ("Os 15 jogos mais baixados desta semana - comece seu fim de semana com os melhores jogos:\n\n"
             "1. God of War II [7.95 GB]\n/download1728 /cover1728\n2. Dragon Ball Z - Budokai Tenkaichi 3 [2.98 GB]\n"
             "/download291 /cover291\n3. Shadow of the Colossus [910.6 MB]\n/download176 /cover176\n\nTodos os nossos projetos:\n/allbots")


def test_formato_real_torrent_library_sem_ia():
    itens = B.interpretar([{"id": 7, "texto": LISTA_REAL, "botoes": [{"texto": "-1-"}, {"texto": "2"}]}], {}, "ps3")
    assert [(i["titulo"], i["tamanho"], i["cmd_download"], i["cmd_cover"]) for i in itens] == [
        ("God Hand", "1.46 GB", "/download1680", "/cover1680"), ("God of War II", "7.95 GB", "/download1728", "/cover1728"),
        ("God of War II, 2", "2.96 GB", "/download2749", "/cover2749"), ("God of War - Ascension", "35.1 GB", "/download9001", "/cover9001")]
    assert itens[2]["edicao"] == "2" and itens[2]["titulo_base"] == "God of War II" and itens[0]["id_fonte"] == "1680"
    r = B.interpretar_ranking(RANK_REAL, {})
    assert [(x["pos"], x["titulo"], x["id_fonte"], x["periodo"]) for x in r] == [
        (1, "God of War II", "1728", "semana"), (2, "Dragon Ball Z - Budokai Tenkaichi 3", "291", "semana"),
        (3, "Shadow of the Colossus", "176", "semana")]
    c = B.interpretar_cover([{"id": 1, "texto": "God of War II\nIdiomas: Inglês, Português (Brasil)\nAvaliação: 9.1/10"}], {})
    assert c["idiomas"].startswith("Inglês") and c["pt_br"] is True and c["avaliacao"] == "9.1/10"


def test_relevancia_poe_o_pedido_primeiro_e_separa_a_franquia():
    assert B.relevancia("god of war ascension", "God of War - Ascension") == 1.0
    assert B.relevancia("god of war ascension", "God of War II") < 0.9
    assert B.relevancia("devil king", "Devil Kings") == 1.0
    assert B.relevancia("gta san andreas", "Grand Theft Auto - San Andreas") == 1.0
    assert B.relevancia("god of war", "God Hand") < 0.6


def test_telegram_e_descoberta_nao_aquisicao(paths):
    b = B.salvar(paths, {"nome": "PS2 Library", "tipo": "telegram", "conversa": "x_bot", "plataforma": "ps2"})
    msg = B.adquirir(paths, {"biblioteca": b["id"], "titulo": "God of War", "cmd_download": "/download708"})
    assert msg == B.MOTIVO_SEM_AQUISICAO
