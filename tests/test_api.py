"""Commander API v1 (2.0 Mobile §33): pareamento, token por aparelho, autorização por operação, idempotência,
catálogo separado de arquivos (§2/§3) e o servidor de verdade numa porta local."""
import json
import threading
import time

import pytest

from dc import api
from dc import universal as U
from dc.paths import get_paths


@pytest.fixture
def paths(tmp_path):
    p = get_paths(tmp_path / "dc").ensure()
    agora = time.time()
    U.gravar_batimento(p, {"id": "deck", "nome": "Steam Deck", "visto": agora, "jogos": [
        {"titulo": "Okami", "console": "ps2", "caminho": "/r/okami.iso"},
        {"titulo": "Zelda", "console": "switch", "caminho": "/r/z.nsp"}]})
    U.gravar_batimento(p, {"id": "rg505", "nome": "Anbernic RG505", "visto": agora, "jogos": [
        {"titulo": "Anguna", "console": "gba", "caminho": "SD/GBA/anguna.gba"}]})
    return p


def _token(paths, nome="poco"):
    return api.parear(paths, api.novo_codigo(paths, nome))[1]


def test_codigo_e_de_uso_unico_e_vence(paths):
    c = api.novo_codigo(paths, "poco", agora=1000)
    assert api.parear(paths, c, agora=1000 + 11 * 60) is None  # vencido
    c = api.novo_codigo(paths, "poco")
    assert api.parear(paths, c)[0] == "poco"
    assert api.parear(paths, c) is None  # já usado


def test_token_guardado_so_como_hash_e_revogavel(paths):
    t = _token(paths)
    assert t not in (paths.secrets / "api-tokens.json").read_text()
    assert api.autenticar(paths, f"Bearer {t}") == "poco"
    assert api.revogar(paths, "poco") and api.autenticar(paths, f"Bearer {t}") is None


def test_sem_token_nao_ve_nada(paths):
    assert api.rotear(paths, "GET", "/v1/biblioteca", None, None)[0] == 401
    assert api.rotear(paths, "GET", "/v1/saude", None, None) == (200, {"ok": True, "api": 1})


def test_catalogo_mostra_onde_esta_sem_copiar_nada(paths):
    """Mobile §34.1: jogo só do Deck aparece no catálogo de quem consulta, sem cópia."""
    c, d = api.rotear(paths, "GET", "/v1/biblioteca", None, "poco")
    jogos = {j["titulo"]: j for j in d["jogos"]}
    assert c == 200 and d["total"] == 3
    assert jogos["Okami"]["aparelhos"] == {"deck": "instalado", "rg505": "compatibilidade_duvidosa"}
    assert jogos["Zelda"]["aparelhos"]["rg505"] == "incompativel"
    assert jogos["Anguna"]["aparelhos"] == {"deck": "disponivel_para_instalar", "rg505": "instalado"}
    assert U.pendentes(paths, "rg505") == []  # consultar não pediu instalação nenhuma


def test_aparelho_so_publica_o_proprio_batimento(paths):
    assert api.rotear(paths, "POST", "/v1/batimento", {"id": "deck", "jogos": []}, "poco")[0] == 403
    assert api.rotear(paths, "POST", "/v1/batimento", {"id": "poco", "jogos": []}, "poco")[0] == 200


def test_instalar_com_idempotencia(paths):
    chave = next(j["chave"] for j in api.rotear(paths, "GET", "/v1/biblioteca", None, "poco")[1]["jogos"] if j["titulo"] == "Okami")
    idem = {}
    r1 = api.rotear(paths, "POST", "/v1/instalar", {"chave": chave, "destino": "rg505"}, "poco", idem, "k1")
    r2 = api.rotear(paths, "POST", "/v1/instalar", {"chave": chave, "destino": "rg505"}, "poco", idem, "k1")
    assert r1[0] == 200 and r1 == r2 and len(U.pendentes(paths, "rg505")) == 1


def _porta_livre() -> int:
    """Falha real 29/11/2026: porta fixa colidia com um túnel ssh aberto no PC e o teste falava com o Deck real."""
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


PORTA_TESTE = _porta_livre()


def _http(metodo, rota, corpo=None, token=None):
    import http.client
    c = http.client.HTTPConnection("127.0.0.1", PORTA_TESTE, timeout=3)
    h = {"Authorization": f"Bearer {token}"} if token else {}
    c.request(metodo, rota, body=corpo, headers=h)
    r = c.getresponse()
    return r.status, json.loads(r.read() or b"{}")


def test_servidor_real_em_127(paths, monkeypatch):
    monkeypatch.setattr(api, "enderecos", lambda: ["127.0.0.1"])
    threading.Thread(target=api.servir, args=(paths, PORTA_TESTE), daemon=True).start()
    for _ in range(50):
        try:
            _http("GET", "/v1/saude")
            break
        except OSError:
            time.sleep(0.1)
    assert _http("GET", "/v1/biblioteca")[0] == 401
    t = _token(paths)
    st, d = _http("GET", "/v1/dispositivos", token=t)
    assert st == 200 and {x["id"] for x in d["dispositivos"]} == {"deck", "rg505"}
    assert _http("POST", "/v1/batimento", b"{nao json", token=t)[0] == 400


def test_nunca_escuta_em_todas_as_interfaces(monkeypatch):
    monkeypatch.setattr(api.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 0, "stdout": "0.0.0.0\n"})())
    assert api.enderecos() == ["127.0.0.1"]


def test_intervalo_range():
    assert api.intervalo("bytes=10-", 100) == (10, 99)
    assert api.intervalo("bytes=10-19", 100) == (10, 19)
    assert api.intervalo("bytes=200-", 100) is None and api.intervalo(None, 100) is None


def test_content_length_malformado_ou_negativo_nao_le_o_stream_inteiro():
    assert api.tamanho_corpo(None) == 0 and api.tamanho_corpo("42") == 42
    with pytest.raises(ValueError):
        api.tamanho_corpo("-1")
    with pytest.raises(ValueError):
        api.tamanho_corpo("quarenta")


def test_api_falha_se_nao_conseguir_abrir_todos_os_enderecos(monkeypatch):
    criados = []

    class ServidorFalso:
        def __init__(self, endereco, _handler):
            if endereco[0] == "100.64.0.1":
                raise OSError("ocupada")
            criados.append(self)

        def server_close(self):
            self.fechado = True

    monkeypatch.setattr(api, "ThreadingHTTPServer", ServidorFalso)
    with pytest.raises(OSError, match="100.64.0.1:8766"):
        api._abrir_servidores(["127.0.0.1", "100.64.0.1"], 8766, object)
    assert criados and criados[0].fechado


def test_baixar_arquivo_com_retomada(paths, monkeypatch, tmp_path):
    rom = tmp_path / "Okami.iso"
    rom.write_bytes(bytes(range(256)) * 10)
    bat = {"id": "deck", "nome": "Steam Deck", "visto": time.time(), "jogos": [
        {"titulo": "Okami", "console": "ps2", "caminho": str(rom)}]}
    U.gravar_batimento(paths, bat)
    monkeypatch.setattr(U, "batimento_deck", lambda p: dict(bat, visto=time.time()))  # o servidor regrava o do Deck
    chave = next(x["chave"] for x in U.biblioteca(paths) if x["titulo"] == "Okami")
    monkeypatch.setattr(api, "enderecos", lambda: ["127.0.0.1"])
    threading.Thread(target=api.servir, args=(paths, 18767), daemon=True).start()
    import http.client
    import urllib.parse
    t = _token(paths)
    for _ in range(50):
        try:
            c = http.client.HTTPConnection("127.0.0.1", 18767, timeout=3); c.request("GET", "/v1/saude"); c.getresponse().read(); break
        except OSError:
            time.sleep(0.1)

    def get(rota, h=None):
        c = http.client.HTTPConnection("127.0.0.1", 18767, timeout=5)
        c.request("GET", rota, headers=h or {})
        r = c.getresponse()
        return r.status, r.read(), dict(r.getheaders())
    rota = "/v1/arquivo?chave=" + urllib.parse.quote(chave)
    assert get(rota)[0] == 401  # sem token, nada
    st, corpo, h = get(rota, {"Authorization": f"Bearer {t}"})
    assert st == 200 and corpo == rom.read_bytes()
    st, corpo, h = get(rota, {"Authorization": f"Bearer {t}", "Range": "bytes=2500-"})
    assert st == 206 and corpo == rom.read_bytes()[2500:] and h["Content-Range"] == "bytes 2500-2559/2560"
    assert get("/v1/arquivo?chave=xx", {"Authorization": f"Bearer {t}"})[0] == 404


def test_celular_ve_o_que_pode_instalar_sem_copiar_nada(paths):
    U.gravar_batimento(paths, {"id": "poco", "nome": "POCO", "tipo": "celular", "visto": time.time(), "jogos": []})
    jogos = {j["titulo"]: j for j in api.rotear(paths, "GET", "/v1/biblioteca", None, "poco")[1]["jogos"]}
    assert jogos["Okami"]["aparelhos"]["poco"] == "disponivel_para_instalar"
    assert jogos["Zelda"]["aparelhos"]["poco"] == "compatibilidade_desconhecida"  # Switch no celular: não promete
    assert jogos["Anguna"]["aparelhos"]["poco"] == "compatibilidade_desconhecida"  # não está no Deck: não tem de onde vir


def test_streaming_anfitriao_e_preparar(paths, monkeypatch):
    from dc import pc_remoto
    monkeypatch.setattr(pc_remoto, "carregar_config", lambda p: {"mac": "aa:bb", "porteiro": []})
    monkeypatch.setattr(pc_remoto, "online", lambda cfg, timeout=2.0: None)
    st, d = api.rotear(paths, "GET", "/v1/streaming", None, "poco")
    assert st == 200 and d["anfitrioes"][0]["pronto"] is False and d["anfitrioes"][0]["pode_acordar"]
    monkeypatch.setattr(pc_remoto, "acordar", lambda cfg: (True, "ok"))
    monkeypatch.setattr(pc_remoto, "esperar_pronto", lambda cfg, limite=None: "100.1.1.1")
    assert api.rotear(paths, "POST", "/v1/streaming/preparar", {}, "poco")[1]["pronto"]
    monkeypatch.setattr(pc_remoto, "esperar_pronto", lambda cfg, limite=None: None)
    assert api.rotear(paths, "POST", "/v1/streaming/preparar", {}, "poco")[0] == 504



def test_jogo_publico_manda_a_extensao_do_arquivo_do_deck(paths):
    """Falha real 29/11/2026: o celular salvava "Anguna" sem .gba e o emulador não reconhecia."""
    j = next(j for j in api.rotear(paths, "GET", "/v1/biblioteca", None, "poco")[1]["jogos"] if j["titulo"] == "Okami")
    assert j["extensao"] == ".iso"
