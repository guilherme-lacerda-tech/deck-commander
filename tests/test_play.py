"""Commander Play (pedido do dono 29/11/2026): home com fileiras, página do jogo, lista, avaliação, ações reais."""
import json
import time
from pathlib import Path

import pytest

from dc import api, play
from dc import universal as U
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
    chave = lambda t: next(x["chave"] for x in U.biblioteca(paths) if x["titulo"] == t)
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
            snak = lambda q: {"mainsnak": {"datavalue": {"type": "wikibase-entityid", "value": {"id": q}}}}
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
    assert rotas <= {"home", "fileira", "jogo", "buscar", "acao", "imagem", "perfil", "agora", "descobrir", "relacionados", "trailer", "native", "bibliotecas"}
    acoes = set(re.findall(r'acao: "([a-z_]+)"', js))
    assert acoes <= {"jogar", "marcar", "baixar_fonte", "baixar_em", "maratona", "instalar_native_experimental", "baixar_biblioteca", "cover_biblioteca", "baixar_catalogo_verificado", "preparar_download", "aprovar_download"}
    assert "window.confirm" in js and "Instalar experimental no Deck" in js


def test_frontend_aceita_setas_e_direcional_do_steam_input():
    """O Play não pode depender de um único formato que o Steam Input exponha."""
    js = (Path(api.PLAY_DIR) / "play.js").read_text("utf-8")
    for tecla in ('ArrowRight: "dir"', 'ArrowLeft: "esq"', 'Right: "dir"', 'Left: "esq"'):
        assert tecla in js
    assert "g.axes?.[6]" in js and "g.axes?.[7]" in js
    assert "botaoPressionado" in js and "navigator.webkitGetGamepads" in js
    assert '"Accept", "GamepadA"' in js and '"Cancel", "GamepadB"' in js
    assert "gamepadconnected" in js
    assert '"PageUp", "L1", "GamepadL1"' in js
    assert '"PageDown", "R1", "GamepadR1"' in js and "mudarAba" in js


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


def test_layout_steam_input_do_play_usa_setas_e_escape(tmp_path):
    home = tmp_path / "home"
    modelo = home / ".local/share/Steam/controller_base/templates/controller_neptune_webbrowser.vdf"
    modelo.parent.mkdir(parents=True)
    modelo.write_text('''"controller_mappings"
{
"button_b" { "binding" "mouse_button BACK, ◀️" }
"left_bumper" { "binding" "mouse_button BACK, ◀️" }
"right_bumper" { "binding" "mouse_button FORWARD, ▶️" }
"id" "4" "binding" "mouse_button RIGHT"
"id" "5" "binding" "mouse_button LEFT"
}''', "utf-8")
    base = home / ".local/share/Steam/steamapps/common/Steam Controller Configs/42/config"
    base.mkdir(parents=True)
    (base / "configset_controller_neptune.vdf").write_text('"controller_config"\n{\n}\n', "utf-8")
    (home / ".local/share/Steam/userdata/42").mkdir(parents=True)
    assert play.instalar_layout_controle(home) == ["42"]
    layout = (base / "commander play/controller_neptune.vdf").read_text("utf-8")
    assert "key_press ESCAPE" in layout and "key_press PAGE_UP" in layout and "key_press PAGE_DOWN" in layout
    assert layout.count("key_press F24") == 2
    from dc import vdf
    assert vdf.load_text((base / "configset_controller_neptune.vdf").read_text("utf-8"))["controller_config"]["commander play"] == {"autosave": "1"}
    assert play.instalar_layout_controle(home) == []  # não sobrescreve ajuste posterior do dono


def test_artes_do_atalho_vao_para_a_pasta_de_capas_da_steam(paths, tmp_path):
    """Artes do ChatGPT (29/11): só depois que o plugin criou o atalho; com os nomes da Steam; sem regravar igual."""
    import json

    from dc import plugin_bridge
    home = tmp_path / "home"
    (home / ".local/share/Steam/userdata/123/config").mkdir(parents=True)
    assert play.aplicar_arte(paths, home) == 0  # atalho ainda não existe
    plugin_bridge.done_path(paths).parent.mkdir(parents=True, exist_ok=True)
    plugin_bridge.done_path(paths).write_text(json.dumps({"commander-play": {"appid": 4207749465}}), "utf-8")
    assert play.aplicar_arte(paths, home) == 5
    grid = home / ".local/share/Steam/userdata/123/config/grid"
    assert sorted(p.name for p in grid.iterdir()) == ["4207749465.jpg", "4207749465_hero.jpg", "4207749465_icon.png",
                                                       "4207749465_logo.png", "4207749465p.jpg"]
    assert play.aplicar_arte(paths, home) == 0


def test_play_tem_capa_reserva_e_icone():
    from dc import api
    css = (Path(api.PLAY_DIR) / "play.css").read_text("utf-8")
    assert "/play/arte/reserva.jpg" in css
    for n in ("reserva.jpg", "icone.png", "favicon.png"):
        assert api.arquivo_play("/play/arte/" + n) is not None


def test_arquivado_some_da_home(paths):
    """Os jogos de teste foram arquivados (pedido do dono): não podem aparecer em Continue jogando."""
    ch = next(x["chave"] for x in U.biblioteca(paths) if x["titulo"] == "Devil May Cry 3")
    play.marcar(paths, "lib:" + ch, "Devil May Cry 3", "ps2", estado="arquivado")
    h = play.home(paths)
    assert all(x["titulo"] != "Devil May Cry 3" for f in h["fileiras"] for x in f["itens"])


# ---------------------------------------------------------------- leva 2: DNA, agora, descoberta, relacionados

def _dna_fake(paths, mapa):
    from dc.arquivo_json import gravar as g
    g(paths.data / "play-dna.json", {play._norm(t): {"generos": gs, "modos": [], "fonte": "Wikidata", "em": 1}
                                     for t, gs in mapa.items()})


def test_enriquecer_junta_generos_e_nao_marca_falha_de_rede(paths):
    def abrir(url):
        if "search/page" in url:
            return json.dumps({"pages": [{"key": "DMC3", "title": "Devil May Cry 3"}]}).encode()
        if "summary" in url:
            return json.dumps({"description": "jogo eletrônico de 2005", "extract": "x", "wikibase_item": "Q1"}).encode()
        if "props=claims" in url:
            snak = {"mainsnak": {"datavalue": {"type": "wikibase-entityid", "value": {"id": "Q20"}}}}
            return json.dumps({"entities": {"Q1": {"claims": {"P136": [snak]}}}}).encode()
        return json.dumps({"entities": {"Q20": {"labels": {"pt": {"value": "hack and slash"}}}}}).encode()
    assert play.enriquecer(paths, n=1, abrir=abrir) == 1
    assert play.grupos_de(play.dna(paths)[play._norm("Devil May Cry 3")]) == {"porradaria"}

    def sem_rede(url):
        raise OSError("caiu")
    antes = dict(play.dna(paths))
    play.enriquecer(paths, n=5, abrir=sem_rede)
    assert play.dna(paths) == antes  # rede fora não vira "nada"


def test_agora_so_instalados_e_explica(paths):
    _dna_fake(paths, {"Devil May Cry 3": ["hack and slash"], "Okami": ["jogo eletrônico de aventura"]})
    r = play.agora_sugestoes(paths, "15", "porradaria")
    assert r["itens"][0]["titulo"] == "Devil May Cry 3"
    assert "jogando" in r["itens"][0]["info"].lower() and "porradaria" in r["itens"][0]["info"].lower()
    assert all(x["gid"] for x in r["itens"])  # nada que precise baixar
    assert all(x["titulo"] != "Suikoden" for x in r["itens"])  # só no RG505: fora


def test_home_ganha_fileira_por_genero_com_3_ou_mais(paths):
    _dna_fake(paths, {"Devil May Cry 3": ["hack and slash"], "Okami": ["ação"], "God of War - Ghost of Sparta": ["hack and slash"]})
    h = play.home(paths)
    assert {x["titulo"] for x in _fil(h, "g-porradaria")["itens"]} == {"Devil May Cry 3", "Okami", "God of War - Ghost of Sparta"}


def test_descobrir_tira_o_que_voce_tem_e_o_que_ja_julgou(paths, monkeypatch):
    jogos = [{"nome": "Okami", "nota": 93, "ano": 2006}, {"nome": "Ico", "nota": 90, "ano": 2001},
             {"nome": "Rule of Rose", "nota": 60, "ano": 2006}]
    monkeypatch.setattr("dc.descobrir.melhores", lambda paths, c, g, limite=30, abrir=None: jogos)
    play.marcar(paths, "busca:Rule of Rose ps2", "Rule of Rose ps2", "ps2", estado="sem_interesse")
    titulos = {x["titulo"] for x in play._descobrir(paths, max_consultas=99)["itens"]}
    assert titulos == {"Ico"}
    play.marcar(paths, "busca:Ico ps2", "Ico ps2", "ps2", estado="talvez")
    assert play._descobrir(paths, max_consultas=99)["itens"] == []
    play.marcar(paths, "busca:Ico ps2", "Ico ps2", "ps2", estado="limpar")  # desfazer
    assert [x["titulo"] for x in play._descobrir(paths, max_consultas=99)["itens"]] == ["Ico"]


def test_franquia_e_parecidos(paths, monkeypatch):
    monkeypatch.setattr("dc.descobrir.franquia", lambda paths, nome, abrir=None: ("Q9", [
        {"nome": "Devil May Cry", "ano": 2001}, {"nome": "Devil May Cry 3", "ano": 2005}]))
    r = play.relacionados(paths, "Devil May Cry 3", "franquia")
    assert [x["titulo"] for x in r["itens"]] == ["Devil May Cry", "Devil May Cry 3"] and r["itens"][1]["tem"]
    monkeypatch.setattr("dc.descobrir.parecidos", lambda paths, nome, abrir=None: ("Q9", [
        {"nome": "Bayonetta", "motivo": "2 gênero(s) em comum"}]))
    assert play.relacionados(paths, "Devil May Cry 3", "parecidos")["itens"][0]["info"] == "2 gênero(s) em comum"



def test_baixar_no_celular_so_arquivo_unico_de_console_android(tmp_path):
    iso = tmp_path / "gos.iso"
    iso.write_bytes(b"x")
    assert play._vai_pro_celular({"aparelhos": {"deck": str(iso)}, "console": "psp"})
    assert not play._vai_pro_celular({"aparelhos": {"deck": str(tmp_path)}, "console": "psp"})  # pasta
    assert not play._vai_pro_celular({"aparelhos": {"deck": str(iso)}, "console": "x360"})  # não roda no Android
    assert not play._vai_pro_celular({"aparelhos": {"rg505": "/sd/x.iso"}, "console": "psp"})  # não está no Deck



def test_destinos_por_aparelho_sao_reais(paths, monkeypatch):
    def sem(*a, **k):
        raise OSError("sem rede")
    ch = lambda t: next(x["chave"] for x in U.biblioteca(paths) if x["titulo"] == t)
    d = {x["id"]: x["estado"] for x in play.jogo(paths, "lib:" + ch("Devil May Cry 3"), "Devil May Cry 3", "ps2", abrir=sem)["destinos"]}
    assert d == {"deck": "tem", "rg505": "pode", "celular": "nao", "pc": "pode"}  # /r/dmc3.iso não existe: não vai ao celular
    d = {x["id"]: x["estado"] for x in play.jogo(paths, "rg505:Suikoden (USA)", "Suikoden", "psx", abrir=sem)["destinos"]}
    assert d == {"deck": "pode", "rg505": "tem", "celular": "depois", "pc": "depois"}
    d = {x["id"]: x["estado"] for x in play.jogo(paths, "busca:Halo xbox", "Halo", "xbox", abrir=sem)["destinos"]}
    assert d["rg505"] == "nao" and d["celular"] == "nao" and d["deck"] == "pode"


def test_baixar_em_rg505_sem_estar_no_deck_encaminha_e_mostra_fontes(paths, monkeypatch):
    from types import SimpleNamespace  # noqa: F401
    monkeypatch.setattr("dc.painel.buscar", lambda p, a: {"ok": True, "resultados": [{"i": 0, "titulo": "Ico"}], "fontes": "1 fonte"})
    r = play.baixar_em(paths, {"ref": "busca:Ico ps2", "titulo": "Ico", "console": "ps2", "destinos": ["rg505"]})
    assert r["resultados"] and "RG505: copio assim que" in r["texto"]
    from dc.arquivo_json import ler
    assert ler(paths.data / "encaminhar.json", [])[0]["destinos"] == ["rg505"]
    assert not (paths.data / "dispositivos" / "rg505-fila.json").exists()  # nada copiado antes de baixar



def test_cue_nao_vai_pro_celular(tmp_path):
    """Falha real 29/11/2026: o .cue (índice de 0 MB) aparecia como 'baixar no celular' sem os .bin."""
    cue = tmp_path / "SOTN.cue"
    cue.write_text('FILE "SOTN.bin" BINARY', "utf-8")
    (tmp_path / "SOTN.bin").write_bytes(b"x" * 10)
    assert not play._vai_pro_celular({"aparelhos": {"deck": str(cue)}, "console": "psx"})



def test_descobrir_nao_espera_a_internet(paths, monkeypatch):
    """Falha real 29/11/2026: a aba Descobrir levava 9 s (Wikidata na hora). Sem cache, responde já e aquece depois."""
    chamou = []
    monkeypatch.setattr("dc.descobrir.melhores", lambda *a, **k: chamou.append(1) or [])
    monkeypatch.setattr(play, "_aquecer_em_segundo_plano", lambda paths: None)
    assert play.descobrir(paths)["itens"] == [] and chamou == []


def test_onde_roda_nao_promete_o_que_o_aparelho_nao_roda():
    assert play.onde_roda("ps3")["rotulo"] == "Só Steam Deck"
    assert play.onde_roda("x360")["rotulo"] == "Só Steam Deck"
    r = play.onde_roda("ps2")
    assert r["rotulo"] == "Deck · RG505* · Celular*" and r["nota"]
    assert play.onde_roda("gba")["rotulo"] == "Deck · RG505 · Celular"
    assert play.onde_roda("mastersystem")["niveis"]["rg505"] == "bom"  # apelido do RG505


def test_destino_ps3_nunca_oferece_rg505_nem_celular(paths):
    d = {x["id"]: x for x in play.destinos(paths, None, None, "busca:Demon's Souls ps3", "ps3")}
    assert d["rg505"]["estado"] == "nao" and d["celular"]["estado"] == "nao" and d["deck"]["estado"] == "pode"
    d = {x["id"]: x for x in play.destinos(paths, None, None, "busca:Okami ps2", "ps2")}
    assert "depende do jogo" in d["rg505"]["como"]



def test_pagina_rapida_nao_usa_rede_e_diz_que_falta(paths):
    def proibido(*a, **k):
        raise AssertionError("a página rápida não pode ir à internet")
    j = play.jogo(paths, "busca:Ico ps2", "Ico", "ps2", abrir=proibido, fetch=proibido, com_rede=False)
    assert j["ok"] and j["sobre"] is None and j["completo"] is False and j["destinos"] and j["roda"]


def test_aquecer_fichas_pula_o_que_ja_esta_guardado(paths, monkeypatch):
    chamadas = []
    original = play.jogo

    def jogo(paths_, ref, titulo, console=None, abrir=None, fetch=None, com_rede=True):
        if com_rede:
            chamadas.append(titulo)
        return original(paths_, ref, titulo, console, abrir=lambda u: (_ for _ in ()).throw(OSError("x")),
                        fetch=lambda u, h: b"", com_rede=com_rede)
    monkeypatch.setattr(play, "jogo", jogo)
    monkeypatch.setattr(play, "_descobrir", lambda *a, **k: {"itens": []})
    assert play.aquecer_fichas(paths, n=3) == 3 and len(chamadas) == 3


# ---------------------------------------------------------------- leva 3: DNA estimado, pesos, afinidade, perfil

IA_DMC = {"combate": 3, "espadas": 3, "chefes": 3, "linearidade": 3, "exploracao": 1, "puzzles": 1, "historia": 2,
          "dificuldade": 3, "terror": 0, "duracao_h": 10, "confianca": "alta"}


def test_dna_receber_corta_valores_e_marca_estimativa(paths):
    n = play.dna_receber(paths, [dict(IA_DMC, chave=play._norm("Devil May Cry 3"), combate=9, terror=-4,
                                      duracao_h=99999, confianca="certeza"), {"sem": "chave"}], "qwen2.5:7b")
    ia = play.dna(paths)[play._norm("Devil May Cry 3")]["ia"]
    assert n == 1 and ia["combate"] == 3 and ia["terror"] == 0 and ia["duracao_h"] is None
    assert ia["confianca"] == "baixa" and ia["fonte"] == "estimativa da IA local" and ia["modelo"] == "qwen2.5:7b"


def test_pendentes_pulam_quem_ja_tem_estimativa(paths, monkeypatch):
    monkeypatch.setattr(play, "_descobrir", lambda *a, **k: {"itens": []})
    monkeypatch.setattr(play, "fileira", lambda *a, **k: {"itens": []})
    antes = {x["titulo"] for x in play.dna_pendentes(paths)}
    assert "Devil May Cry 3" in antes
    play.dna_receber(paths, [dict(IA_DMC, chave=play._norm("Devil May Cry 3"))], "m")
    assert "Devil May Cry 3" not in {x["titulo"] for x in play.dna_pendentes(paths)}


def test_pesos_aprendem_com_avaliacao_e_motivos(paths):
    w0 = play.pesos(paths)
    assert w0["puzzles"] < 0 and w0["espadas"] > 0  # ponto de partida do dono
    ch = next(x["chave"] for x in U.biblioteca(paths) if x["titulo"] == "Okami")
    play.marcar(paths, "lib:" + ch, "Okami", "ps2", avaliacao={"nota": "gostei", "gostei": ["história"], "nao_gostei": ["puzzles"]})
    w1 = play.pesos(paths)
    assert w1["historia"] > w0.get("historia", 0) and w1["puzzles"] < w0["puzzles"]


def test_afinidade_explica_sem_inventar():
    w = {"combate": 1, "espadas": 1, "puzzles": -1}
    pts, txt = play.afinidade(IA_DMC, w)
    assert pts > 0 and "combate intenso" in txt
    assert play.afinidade(None, w) == (0.0, "")


def test_fileiras_do_dna_aparecem_com_3_jogos(paths):
    for t in ("Devil May Cry 3", "Okami", "God of War - Ghost of Sparta"):
        play.dna_receber(paths, [dict(IA_DMC, chave=play._norm(t))], "m")
    h = play.home(paths)
    f = _fil(h, "ia-espada")
    assert f and "IA local" in f["motivo"] and len(f["itens"]) == 3


def test_perfil_manual_e_voltar_ao_aprendido(paths):
    play.salvar_perfil(paths, {"pesos_manuais": {"puzzles": 2, "inventado": 9}})
    assert play.pesos(paths)["puzzles"] == 2 and "inventado" not in play.pesos(paths)
    play.salvar_perfil(paths, {"pesos_manuais": None})
    assert play.pesos(paths)["puzzles"] < 0
    c = play.perfil_completo(paths)
    assert c["ok"] and set(c["tracos"]) >= {"combate", "puzzles"}


def test_agente_do_pc_estima_dna_com_json_da_ia():
    import importlib.util
    spec = importlib.util.spec_from_file_location("ag", Path(__file__).resolve().parents[1] / "tools/pc/rg505_agente.py")
    ag = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ag)
    pedidos = []
    r = ag.estimar_dna({"chave": "k", "titulo": "Devil May Cry 3", "console": "PS2", "generos": ["hack and slash"]},
                       perguntar=lambda corpo: pedidos.append(corpo) or json.dumps(IA_DMC))
    assert r["chave"] == "k" and r["espadas"] == 3
    assert pedidos[0]["format"] == "json" and "Devil May Cry 3" in pedidos[0]["prompt"]
    assert ag.estimar_dna({"chave": "k", "titulo": "x"}, perguntar=lambda c: "não é json") is None



def test_ia_do_pc_espera_quando_a_placa_esta_ocupada():
    import importlib.util
    spec = importlib.util.spec_from_file_location("ag", Path(__file__).resolve().parents[1] / "tools/pc/rg505_agente.py")
    ag = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ag)
    assert ag.gpu_ocupada("87 %") and not ag.gpu_ocupada("3 %") and not ag.gpu_ocupada("")



def test_maratona_poe_a_franquia_na_lista_sem_baixar(paths, monkeypatch):
    monkeypatch.setattr("dc.descobrir.franquia", lambda paths, nome, abrir=None: ("Q9", [
        {"nome": "Devil May Cry", "ano": 2001}, {"nome": "Devil May Cry 2", "ano": 2003}, {"nome": "Devil May Cry 3", "ano": 2005}]))
    ch = next(x["chave"] for x in U.biblioteca(paths) if x["titulo"] == "Devil May Cry 3")
    play.marcar(paths, "lib:" + ch, "Devil May Cry 3", "ps2", estado="zerado")
    r = play.maratona(paths, "Devil May Cry 3")
    assert r["ok"] and "2 jogo(s)" in r["texto"]
    est = {e["titulo"]: e.get("estado") for e in U.estados(paths).values()}
    assert est["Devil May Cry"] == "quero" and est["Devil May Cry 3"] == "zerado"  # o zerado não muda
    assert not (paths.data / "dispositivos" / "rg505-fila.json").exists()


def test_sem_spoilers_fica_no_perfil(paths):
    assert play.salvar_perfil(paths, {"sem_spoilers": True})["sem_spoilers"] is True
    assert play.perfil(paths)["sem_spoilers"] is True



def test_versoes_por_plataforma_com_onde_roda(paths, monkeypatch):
    monkeypatch.setattr("dc.descobrir.versoes", lambda paths, nome, abrir=None: ("Q1", [
        {"console": "ps2", "plataforma": "PS2", "nota": 84}, {"console": "pc", "plataforma": "PC", "nota": 92}]))
    r = play.relacionados(paths, "Devil May Cry 3", "versoes")
    assert [v["console"] for v in r["linhas"]] == ["pc", "ps2"] and r["linhas"][1]["roda"].startswith("Deck")



def test_trailer_oficial_so_com_nome_certo_e_nunca_com_jogo_aberto(paths, monkeypatch):
    monkeypatch.setattr("dc.ops.game_running", lambda: False)
    def abrir(url):
        if "storesearch" in url:
            return json.dumps({"items": [{"id": 6550, "name": "Devil May Cry 3 Special Edition"},
                                         {"id": 1, "name": "Devil May Cry 3"}]}).encode()
        return json.dumps({"1": {"data": {"movies": [{"name": "Trailer", "mp4": {"480": "https://cdn/t.mp4"}}]}}}).encode()
    r = play.trailer(paths, "Devil May Cry 3", abrir=abrir)
    assert r["url"] == "https://cdn/t.mp4" and "Steam" in r["fonte"]
    assert play.trailer(paths, "Jogo Que Nao Existe", abrir=lambda u: json.dumps({"items": [{"id": 9, "name": "Outro"}]}).encode())["url"] is None
    monkeypatch.setattr("dc.ops.game_running", lambda: True)
    assert play.trailer(paths, "Devil May Cry 3", abrir=abrir)["ok"] is False


def test_video_tocando_mantem_a_tela_acesa():
    """Pedido 29/11: cutscene/trailer não pode apagar a tela no meio (app do celular/RG505 e navegador do Deck)."""
    from dc import api
    js = (Path(api.PLAY_DIR) / "play.js").read_text("utf-8")
    assert "DCApp?.telaLigada?.(ligada)" in js and 'navigator.wakeLock.request("screen")' in js
    assert '"pause", "ended"' in js
    kt = (Path(api.PLAY_DIR).parents[1] / "mobile/app/src/main/java/br/deckcommander/mobile/PlayWeb.kt").read_text("utf-8")
    assert "fun telaLigada(ligada: Boolean)" in kt and "web.keepScreenOn = false" in kt
    main = (Path(api.PLAY_DIR).parents[1] / "mobile/app/src/main/java/br/deckcommander/mobile/MainActivity.kt")
    assert "FLAG_KEEP_SCREEN_ON" in main.read_text("utf-8")  # 29/11: com o app aberto a tela fica sempre acesa


def test_foco_vertical_centraliza_a_fileira():
    """29/11 (RG505): ao descer com o controle, o nome embaixo da capa não pode ficar fora da tela."""
    from dc import api
    js = (Path(api.PLAY_DIR) / "play.js").read_text("utf-8")
    assert "UMA rolagem só" in js and "c.bottom + 28 - innerHeight" in js
    assert 'e.closest(".topo") && !atual.closest(".topo") ? 5000 : 0' in js  # subir não pula para as abas
    assert "scroll-margin-bottom" in (Path(api.PLAY_DIR) / "play.css").read_text("utf-8")
