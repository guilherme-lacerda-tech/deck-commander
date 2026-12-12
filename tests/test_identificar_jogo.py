"""Falha real 12/12: "devil king" abria página sem plataforma ("não roda", botões apagados, capa quebrada)."""
import json
import urllib.parse
from types import SimpleNamespace

from dc import play as P
from dc import universal as U
from dc import vitrine as V


def _abrir_fake(url: str) -> bytes:
    u = urllib.parse.urlparse(url)
    q = dict(urllib.parse.parse_qsl(u.query))
    if "search/page" in u.path:
        if "video game" in q["q"]:
            pags = [{"title": "Devil May Cry 5", "key": "Devil_May_Cry_5", "description": "2019 video game"}]
        else:
            pags = [{"title": "The Devil Is a Part-Timer!", "key": "X", "description": "Japanese light novel series"},
                    {"title": "Devil Kings", "key": "Devil_Kings", "description": "2005 video game"}]
        return json.dumps({"pages": pags}).encode()
    if "page/summary/Devil_Kings" in u.path:
        return json.dumps({"title": "Devil Kings", "wikibase_item": "Q1", "extract": "Devil Kings é um jogo da Capcom.",
                           "originalimage": {"source": "https://upload.example/Devil_Kings.jpg"}}).encode()
    if q.get("props") == "claims":
        return json.dumps({"entities": {"Q1": {"claims": {
            "P400": [{"mainsnak": {"datavalue": {"value": {"id": "Q3"}}}}, {"mainsnak": {"datavalue": {"value": {"id": "Q2"}}}}],
            "P577": [{"mainsnak": {"datavalue": {"value": {"time": "+2005-10-20T00:00:00Z"}}}}]}}}}).encode()
    if q.get("props") == "labels":
        return json.dumps({"entities": {"Q2": {"labels": {"mul": {"value": "PlayStation 2"}}},
                                        "Q3": {"labels": {"en": {"value": "PlayStation 3"}}}}}).encode()
    raise OSError("inesperado " + url)


def test_identifica_nome_plataforma_original_e_ano(tmp_path):
    p = SimpleNamespace(state=tmp_path)
    r = V.identificar(p, "devil king", _abrir_fake)
    assert r["titulo"] == "Devil Kings" and r["consoles"] == ["ps2", "ps3"] and r["ano"] == "2005"
    assert r["capa_url"].endswith("Devil_Kings.jpg")
    assert V.identificar(p, "devil king", lambda u: (_ for _ in ()).throw(AssertionError("sem cache"))) == r


def test_desconhecido_nao_vira_registro_e_sem_rede_nao_grava(tmp_path):
    p = SimpleNamespace(state=tmp_path)
    assert V.identificar(p, "jogo xyz", lambda u: json.dumps({"pages": []}).encode()) is None
    def caiu(u):
        raise OSError("sem rede")
    assert V.identificar(p, "outro jogo", caiu) is None
    assert V.identificar(p, "outro jogo", _abrir_fake, so_cache=True) is None  # nada gravado


def test_falta_de_dado_nao_e_incompatibilidade():
    assert P.onde_roda(None)["rotulo"] == "Plataforma não identificada"
    assert P.onde_roda("ps2")["niveis"]["deck"] == "bom"


def test_console_pelo_nome_nao_duplica():
    assert U.codigo_console("GBA") == "gba" and U.codigo_console("Master System") == "mastersystem"
    assert U.codigo_console("sms") == "mastersystem" and U.codigo_console(None) is None


def test_erro_de_digitacao_usa_titulo_real_parecido(tmp_path):
    import json, types
    from dc import vitrine as V
    p = types.SimpleNamespace(state=tmp_path, data=tmp_path, cache=tmp_path)
    def abrir(url):
        if "opensearch" in url:
            return json.dumps(["devi king", ["Devi Kanya Kumari", "Devil Kings"]])
        if "list=search" in url:
            return json.dumps({"query": {"search": []}})
        if "search/page" in url:
            q = url.split("q=")[1].split("&")[0]
            pages = [{"key": "Devil_Kings", "title": "Devil Kings", "description": "2005 video game"}] if q.startswith("Devil") else []
            return json.dumps({"pages": pages})
        if "page/summary" in url:
            return json.dumps({"title": "Devil Kings", "extract": "Jogo.", "wikibase_item": None})
        raise OSError("sem rede")
    r = V.identificar(p, "devi king", abrir=lambda u, *a, **k: abrir(u).encode())
    assert r["titulo"] == "Devil Kings" and r["corrigido_de"] == "devi king"
