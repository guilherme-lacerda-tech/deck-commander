"""Vitrine ("minha Netflix de jogos", pedido do dono 29/11/2026): navegar sem encher a biblioteca, ver e baixar."""
import json
import time

import pytest

from dc import api, painel, trazer_rg505 as T, universal as U, vitrine as V
from dc.paths import get_paths


@pytest.fixture
def paths(tmp_path, monkeypatch):
    monkeypatch.setattr("dc.receber.ler_jogos_pc", lambda home=None: {"jogos": [
        {"id": "pc-hades", "titulo": "Hades", "console": "pc", "tamanho": 15 * 10**9},
        {"id": "pc-okami", "titulo": "Okami", "console": "ps2", "tamanho": 10**9}]})
    p = get_paths(tmp_path / "dc").ensure()
    U.gravar_batimento(p, {"id": "deck", "visto": time.time(), "jogos": [
        {"titulo": "Okami", "console": "ps2", "caminho": "/r/okami.iso", "game_id": "ps2-okami"}]})
    U.gravar_batimento(p, {"id": "rg505", "visto": time.time(), "jogos": [
        {"titulo": "Suikoden (USA)", "console": "psx", "caminho": "/sd/PSX/Suikoden (USA).cue"}]})
    return p


def test_prateleira_aparelhos_junta_rg505_e_pc_sem_o_que_o_deck_tem(paths):
    itens = V.aparelhos(paths)
    assert [(x["ref"], x["info"]) for x in itens] == [("rg505:Suikoden (USA)", "No RG505"), ("pc:pc-hades", "No PC · 15.00 GB")]


def test_mais_bem_avaliados_marca_o_que_voce_tem(paths, monkeypatch):
    monkeypatch.setattr("dc.descobrir.melhores", lambda paths, c, g, limite=40, abrir=None: [
        {"nome": "Okami", "nota": 93, "tipo_nota": "plataforma", "ano": 2006},
        {"nome": "Shadow of the Colossus", "nota": 91, "tipo_nota": "plataforma", "ano": 2005}])
    itens = V.melhores(paths, "ps2")
    assert itens[0]["tem"] and itens[0]["info"].startswith("Você tem · Nota 93")
    assert not itens[1]["tem"] and itens[1]["ref"] == "busca:Shadow of the Colossus ps2"


def test_detalhes_com_resumo_da_wikipedia_e_cache(paths):
    chamadas = []

    def abrir(url):
        chamadas.append(url)
        if "search/page" in url:
            return json.dumps({"pages": [{"key": "Suikoden_(série)"}, {"key": "Suikoden"}]}).encode()
        if "Suikoden_" in url:  # a série não é "jogo": pula
            return json.dumps({"description": "série de jogos", "extract": "x"}).encode()
        return json.dumps({"description": "videojogo de 1995", "extract": "Suikoden é um RPG da Konami.",
                           "content_urls": {"desktop": {"page": "https://pt.wikipedia.org/wiki/Suikoden"}}}).encode()
    d = V.detalhes(paths, "rg505:Suikoden (USA)", "Suikoden (USA)", "psx", abrir=abrir, fetch=lambda u, h: b"")
    assert d["sobre"]["texto"] == "Suikoden é um RPG da Konami." and d["sobre"]["fonte"] == "Wikipédia"
    assert d["onde"] == ["Anbernic RG505"] and not d["tem"] and d["acao"] == "Trazer do RG505"
    n = len(chamadas)
    V.detalhes(paths, "rg505:Suikoden (USA)", "Suikoden (USA)", "psx", abrir=abrir)
    assert len(chamadas) == n  # segunda vez vem do cache: nada de internet


def test_capa_vira_data_uri(paths):
    def fetch(url, h):
        if "autocomplete" in url:
            return json.dumps({"success": True, "data": [{"id": 7, "name": "Suikoden"}]}).encode()
        if "grids/game/7" in url:
            return json.dumps({"success": True, "data": [{"url": "https://x/a.png", "thumb": "https://x/t.jpg"}]}).encode()
        return b"\xff\xd8img"
    assert V.capa(paths, "Suikoden (USA)", fetch).startswith("data:image/jpeg;base64,")


def test_baixar_do_rg505_poe_na_fila_e_o_resto_vai_pela_busca(paths):
    assert "Na fila" in V.baixar(paths, "rg505:Suikoden (USA)")
    assert T.pendentes(paths)[0]["console"] == "psx"
    with pytest.raises(ValueError):
        V.baixar(paths, "busca:Shadow of the Colossus ps2")
    assert V.termo_busca("busca:Shadow of the Colossus ps2") == "Shadow of the Colossus ps2"


def test_painel_e_api_expoem_a_vitrine(paths):
    pt = painel.Ponte(paths) if hasattr(painel, "Ponte") else None
    r = painel.vitrine(pt, {"prateleira": "aparelhos"})
    assert r["ok"] and r["itens"][0]["console_nome"] and {"data": "ps2", "label": "PS2"} in r["consoles"]
    cod, corpo = api._rotear_autenticado(paths, "GET", "/v1/vitrine", {"prateleira": "aparelhos"}, {}, "poco")
    assert cod == 200 and len(corpo["itens"]) == 2
    cod, corpo = api._rotear_autenticado(paths, "POST", "/v1/vitrine/baixar", {}, {"ref": "busca:x"}, "poco")
    assert cod == 409


def test_nome_de_arquivo_vira_nome_de_jogo():
    assert V.nome_bonito("5535_-_Inazuma_Eleven_EUR_NDS-DDumpers") == "Inazuma Eleven"
    assert V.nome_bonito("0037 - Super Mario 64 DS (U)(Trashman)") == "Super Mario 64 DS"
    assert V.nome_bonito("Legend of Zelda, The - A Link to the Past (USA)") == "The Legend of Zelda - A Link to the Past"
    assert V.nome_bonito("Simpsons Game, The (USA)") == "The Simpsons Game"
    assert V.nome_bonito("Pokemon Glazed") == "Pokemon Glazed"
    assert V.nome_bonito("astro_hunter-0.2.sms") == "astro hunter"


def test_resumo_de_outro_jogo_da_serie_nao_vale():
    """Falha real 29/11/2026: "Alone in the Dark - The New Nightmare" mostrava o resumo do jogo de 1992."""
    def abrir(url):
        if "search/page" in url:
            return json.dumps({"pages": [{"key": "Alone_in_the_Dark", "title": "Alone in the Dark"},
                                         {"key": "Alone_in_the_Dark:_The_New_Nightmare",
                                          "title": "Alone in the Dark: The New Nightmare"}]}).encode()
        if "New_Nightmare" in url:
            return json.dumps({"description": "jogo eletrônico de 2001", "extract": "O de 2001."}).encode()
        return json.dumps({"description": "jogo eletrônico de 1992", "extract": "O de 1992."}).encode()
    assert V.sobre("Alone in the Dark - The New Nightmare (USA) (Disc 1)", abrir)["texto"] == "O de 2001."


def test_nome_parecido_demais_nao_vale():
    """Falha real 29/11/2026: "astro hunter" (homebrew) mostrava o resumo do Astro Bot."""
    def abrir(url):
        if "search/page" in url:
            return json.dumps({"pages": [{"key": "Astro_Bot", "title": "Astro Bot"}]}).encode()
        return json.dumps({"description": "jogo eletrônico de 2024", "extract": "Astro Bot."}).encode()
    assert V.sobre("astro_hunter-0.2.sms", abrir) is None
