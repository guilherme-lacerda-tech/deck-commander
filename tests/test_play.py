"""Commander Play (pedido do dono 29/11/2026): home com fileiras, página do jogo, lista, avaliação, ações reais."""
import json
import time
from pathlib import Path

import pytest

from dc import api, play, universal as U
from dc.arquivo_json import gravar
from dc.paths import get_paths


@pytest.fixture
def paths(tmp_path, monkeypatch):
    monkeypatch.setattr("dc.receber.ler_jogos_pc", lambda home=None: {"jogos": []})
    p = get_paths(tmp_path / "dc").ensure()
    gravar(p.data / "launch-map.json", {
        "ps2-dmc3": {"title": "Devil May Cry 3", "console": "ps2", "rom": "/r/dmc3.iso"},
        "ps2-okami": {"title": "Okami", "console": "ps2", "rom": "/r/okami.iso"},
        "psp-gow": {"title": "God of War - Ghost of Sparta", "console": "psp", "rom": "/r/gos.iso"}})
    U.gravar_batimento(p, U.batimento_deck(p, raizes=[]))
    U.gravar_batimento(p, {"id": "rg505", "visto": time.time(), "jogos": [
        {"titulo": "Suikoden (USA)", "console": "psx", "caminho": "/sd/PSX/Suikoden (USA).cue"},
        {"titulo": "Okami", "console": "ps2", "caminho": "/sd/PS2/okami.iso"}]})
    (p.logs).mkdir(parents=True, exist_ok=True)
    (p.logs / "launch.log").write_text("2026-11-28T20:00:00+00:00 lançando ps2-dmc3: x\n", "utf-8")
    return p


def _fil(h, fid):
    return next((f for f in h["fileiras"] if f["id"] == fid), None)


def test_home_tem_continuar_aparelhos_e_nunca_abertos(paths):
    h = play.home(paths)
    assert [x["titulo"] for x in _fil(h, "continuar")["itens"]] == ["Devil May Cry 3"]
    assert h["destaque"]["titulo"] == "Devil May Cry 3" and h["destaque"]["gid"] == "ps2-dmc3"
    assert [x["titulo"] for x in _fil(h, "aparelhos")["itens"]] == ["Suikoden"]
    assert {x["titulo"] for x in _fil(h, "nunca")["itens"]} == {"Okami", "God of War - Ghost of Sparta"}
    assert _fil(h, "recomendados")["lazy"] and _fil(h, "porque_jogou")["lazy"]


def test_lista_estado_e_sem_interesse_somem_da_home(paths):
    play.marcar(paths, "busca:Shadow of the Colossus ps2", "Shadow of the Colossus ps2", "ps2", estado="quero")
    play.marcar(paths, "lib:" + next(x["chave"] for x in U.biblioteca(paths) if x["titulo"] == "Okami"), "Okami", "ps2",
                estado="sem_interesse")
    h = play.home(paths)
    assert [x["titulo"] for x in _fil(h, "minha_lista")["itens"]] == ["Shadow of the Colossus"]  # só catálogo, nada baixado
    assert all(x["titulo"] != "Okami" for f in h["fileiras"] for x in f["itens"])
    assert not (paths.data / "dispositivos" / "rg505-fila.json").exists()


def test_avaliacao_com_motivos_dos_dois_lados(paths):
    ref = "lib:" + next(x["chave"] for x in U.biblioteca(paths) if x["titulo"] == "Devil May Cry 3")
    play.marcar(paths, ref, "Devil May Cry 3", "ps2", avaliacao={"nota": "adorei", "gostei": ["combate", "espadas", "x"],
                                                              "nao_gostei": ["puzzles"]})
    e = U.estados(paths)[ref[4:]]
    assert e["avaliacao"] == "adorei" and e["gostei"] == ["combate", "espadas"] and e["nao_gostei"] == ["puzzles"]
    with pytest.raises(ValueError):
        play.marcar(paths, ref, "Devil May Cry 3", "ps2", avaliacao={"nota": "10/10"})


def test_pagina_mostra_so_acoes_reais(paths):
    def sem(*a, **k):
        raise AssertionError("a página não baixa capa em base64")
    chave = lambda t: next(x["chave"] for x in U.biblioteca(paths) if x["titulo"] == t)  # noqa: E731
    j = play.jogo(paths, "lib:" + chave("Devil May Cry 3"), "Devil May Cry 3", "ps2", abrir=_sem_rede, fetch=sem)
    assert [a["id"] for a in j["acoes"]] == ["jogar", "instalar_rg505"] and j["acoes"][0]["rotulo"] == "Continuar"
    j = play.jogo(paths, "lib:" + chave("Okami"), "Okami", "ps2", abrir=_sem_rede, fetch=sem)
    assert [a["id"] for a in j["acoes"]] == ["jogar"]  # já está no RG505: não oferece instalar lá
    j = play.jogo(paths, "rg505:Suikoden (USA)", "Suikoden", "psx", abrir=_sem_rede, fetch=sem)
    assert [a["id"] for a in j["acoes"]] == ["trazer_rg505"]
    j = play.jogo(paths, "busca:Shadow of the Colossus ps2", "Shadow of the Colossus", "ps2", abrir=_sem_rede, fetch=sem)
    assert [a["id"] for a in j["acoes"]] == ["onde_baixar"] and j["sobre"] is None and j["ficha"] is None


def _sem_rede(url):
    raise OSError("sem internet")


def test_jogar_recusa_com_jogo_aberto_e_abre_pelo_atalho(paths, monkeypatch):
    monkeypatch.setattr("dc.ops.game_running", lambda: True)
    assert "Já tem um jogo aberto" in play.acao(paths, {"acao": "jogar", "gid": "ps2-dmc3"})["erro"]
    monkeypatch.setattr("dc.ops.game_running", lambda: False)
    assert "não está instalado" in play.acao(paths, {"acao": "jogar", "gid": "ps2-nada"})["erro"]
    abertos = []
    monkeypatch.setattr(play, "abrir_jogo", lambda gid: abertos.append(gid) or True)
    assert play.acao(paths, {"acao": "jogar", "gid": "ps2-dmc3"})["ok"] and abertos == ["ps2-dmc3"]


def test_imagem_usa_arte_local_e_nunca_sai_da_pasta(paths):
    arte = paths.data / "art" / "ps2-dmc3"
    arte.mkdir(parents=True)
    (arte / "imgp.png").write_bytes(b"png")
    assert play.imagem(paths, "Devil May Cry 3", "capa", "ps2-dmc3", fetch=lambda u, h: b"") == arte / "imgp.png"
    chamadas = []

    def fetch(url, h):
        chamadas.append(url)
        raise OSError("sem rede")
    assert play.imagem(paths, "Jogo", "capa", "../../etc", fetch=fetch) is None
    assert play.imagem(paths, "Jogo", "capa", None, fetch=fetch) is None  # falha guardada por 1 dia
    n = len(chamadas)
    assert play.imagem(paths, "Jogo", "capa", None, fetch=fetch) is None and len(chamadas) == n


def test_wikidata_vira_ficha_com_nomes(paths):
    def abrir(url):
        if "props=claims" in url:
            snak = lambda q: {"mainsnak": {"datavalue": {"type": "wikibase-entityid", "value": {"id": q}}}}  # noqa: E731
            return json.dumps({"entities": {"Q1": {"claims": {
                "P577": [{"mainsnak": {"datavalue": {"value": {"time": "+2005-02-17T00:00:00Z"}}}}],
                "P178": [snak("Q10")], "P136": [snak("Q20")], "P400": [snak("Q30"), snak("Q31")],
                "P179": [snak("Q40")]}}}}).encode()
        return json.dumps({"entities": {"Q40": {"labels": {}},
                                        "Q10": {"labels": {"en": {"value": "Capcom"}}},
                                        "Q20": {"labels": {"pt": {"value": "hack and slash"}}},
                                        "Q30": {"labels": {"pt-br": {"value": "PlayStation 2"}}},
                                        "Q31": {"labels": {"mul": {"value": "Nintendo Switch 2"}}}}}).encode()
    f = play._wikidata("Q1", abrir)
    assert f["ano"] == "2005" and f["desenvolvedora"] == ["Capcom"] and f["generos"] == ["hack and slash"]
    assert f["plataformas"] == ["PlayStation 2", "Nintendo Switch 2"] and f["fonte"] == "Wikidata"
    assert f["franquia"] == []  # sem nome em idioma nenhum: não mostra "Q40" (falha real 29/11/2026)


def test_api_serve_a_pagina_e_aceita_o_proprio_deck(paths):
    assert api.arquivo_play("/play/") == Path(api.PLAY_DIR / "index.html").resolve()
    assert api.arquivo_play("/play/play.js").name == "play.js"
    assert api.arquivo_play("/play/../api.py") is None and api.arquivo_play("/play/%2e%2e/api.py") is None
    cod, h = api.rotear(paths, "GET", "/v1/play/home", None, None)
    assert cod == 401  # sem token e sem ser o próprio Deck: nada
    cod, h = api.rotear(paths, "GET", "/v1/play/home", None, "deck")
    assert cod == 200 and h["fileiras"]
    cod, r = api.rotear(paths, "POST", "/v1/play/acao", {"acao": "marcar", "ref": "busca:Ico ps2", "titulo": "Ico ps2",
                                                         "console": "ps2", "estado": "quero"}, "deck")
    assert cod == 200 and "Quero jogar" in r["texto"]


def test_frontend_so_chama_rotas_que_existem():
    js = (Path(api.PLAY_DIR) / "play.js").read_text("utf-8")
    import re
    rotas = set(re.findall(r'"/v1/play/([a-z]+)', js))
    assert rotas <= {"home", "fileira", "jogo", "buscar", "acao", "imagem", "perfil"}
    acoes = set(re.findall(r'acao: "([a-z_]+)"', js))
    assert acoes <= {"jogar", "marcar", "baixar_fonte"}


def test_atalho_na_steam_uma_vez_e_script_seguro(paths, tmp_path):
    linhas = []
    alvo = play.instalar_atalho(paths, linhas, home=tmp_path / "home")
    txt = alvo.read_text("utf-8")
    assert "--kiosk" in txt and "--profile" in txt and "127.0.0.1:8766/play/" in txt
    assert 'user_pref("dom.gamepad.enabled", true);' in txt and 'user_pref("toolkit.telemetry.enabled", false);' in txt
    from dc import plugin_bridge
    assert plugin_bridge.pending(paths) == ["commander-play"]
    play.instalar_atalho(paths, linhas, home=tmp_path / "home")
    assert plugin_bridge.pending(paths) == ["commander-play"] and linhas[-1] == "Commander Play: lançador atualizado"


def test_arquivado_some_da_home(paths):
    """Os jogos de teste foram arquivados (pedido do dono): não podem aparecer em Continue jogando."""
    ch = next(x["chave"] for x in U.biblioteca(paths) if x["titulo"] == "Devil May Cry 3")
    play.marcar(paths, "lib:" + ch, "Devil May Cry 3", "ps2", estado="arquivado")
    h = play.home(paths)
    assert all(x["titulo"] != "Devil May Cry 3" for f in h["fileiras"] for x in f["itens"])
