"""Plataforma 'ports' (pedido do dono, 28/11/2026): acompanhar ports nativos e decidir se algum compensa."""
import io
import json
import urllib.error

from dc import bot, ports_nativos, syncer
from dc.paths import get_paths


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def rel(tag, data, nomes):
    return json.dumps([{"tag_name": tag, "published_at": data + "T00:00:00Z", "html_url": "https://github.com/x/y",
                        "prerelease": False, "assets": [{"name": n} for n in nomes]}]).encode()


def test_catalogo_tem_os_ports_conferidos():
    ids = {p["id"] for p in ports_nativos.catalogo(get_paths("/nao/existe"))}
    assert {"dkb", "totk", "gow1", "soh"} <= ids


def test_releases_cache_e_limite_do_github(tmp_path):
    paths = get_paths(tmp_path).ensure()
    ports = [{"id": "a", "repo": "x/a"}, {"id": "b", "repo": "x/b"}, {"id": "c", "repo": "x/c"}]
    chamadas = []

    def abrir(req, timeout):
        chamadas.append(req.full_url)
        if "/x/b/" in req.full_url:
            raise urllib.error.HTTPError(req.full_url, 403, "rate limit", {}, None)
        return Resp(rel("v1.0", "2026-11-28", ["Jogo-x86_64.AppImage"]))
    c = ports_nativos.releases(paths, ports, abrir=abrir, agora=1000)
    assert c["a"]["versao"] == "v1.0" and c["a"]["linux"] is True
    assert "limite do GitHub" in c["b"]["erro"] and "c" not in c  # parou de consultar ao bater no limite
    n = len(chamadas)
    ports_nativos.releases(paths, ports[:1], abrir=abrir, agora=1000 + 3600)
    assert len(chamadas) == n  # "a" ainda no cache de 24 h


def test_aviso_de_versao_nova_so_depois_da_primeira_vez(tmp_path):
    paths = get_paths(tmp_path).ensure()
    assert ports_nativos.novidades(paths, {"dkb": {"versao": "v0.5.3"}}) == []  # 1ª vez só registra
    avisos = ports_nativos.novidades(paths, {"dkb": {"versao": "v0.5.4", "data": "2026-11-28"}})
    assert len(avisos) == 1 and "v0.5.4" in avisos[0] and "/port dkb" in avisos[0]
    assert ports_nativos.novidades(paths, {"dkb": {"versao": "v0.5.4"}}) == []


def test_bot_ports_lista_e_detalhe(tmp_path, monkeypatch):
    b = bot.Bot(get_paths(tmp_path).ensure(), "TOK")
    b.cfg["allowed"] = [1]
    b.sent = []
    b.call = lambda method, **kw: b.sent.append(kw) or []
    b.limited = lambda uid: False
    monkeypatch.setattr(syncer, "_cfg", lambda p: {"downloads_root": str(tmp_path / "dl")})
    from dc import transferir
    monkeypatch.setattr(transferir, "carregar_mapa", lambda *a: {"switch2-dkb": {"title": "Donkey Kong Bananza", "console": "switch2"}})
    monkeypatch.setattr(ports_nativos, "releases", lambda paths, ports, **k: {
        "dkb": {"versao": "v0.5.4", "data": "2026-11-28", "linux": True}})
    assert "Conferindo" in b.handle_message({"from": {"id": 1}, "chat": {"id": 9}, "text": "ports"})
    for d in b.ports_pedidos.values():
        d["future"].result(timeout=5)
    b.notify_ports()
    txt = b.sent[-1]["text"]
    assert txt.index("Donkey Kong Bananza") < txt.index("Ocarina")  # o que você tem vem primeiro
    assert "v0.5.4 (2026-11-28)" in txt and "🐧 Linux" in txt and "você tem o jogo" in txt
    det = b.handle_message({"from": {"id": 1}, "chat": {"id": 9}, "text": "/port gow1"})
    assert "SCUS-97399" in det and "github.com/Vnnc1/gow-native-pc" in det
