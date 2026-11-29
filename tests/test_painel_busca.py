"""Busca e download pelo painel do Decky (2.0 §35, melhoria 10): o painel só pede; o bot baixa com as regras dele."""
import json

from dc import busca, painel
from dc.paths import get_paths


class Q:
    def torrents(self, *a, **k):
        return []


def test_buscar_e_pedir_download(tmp_path, monkeypatch):
    p = get_paths(tmp_path).ensure()
    r = busca.resultado("prowlarr", "x1", "Daxter (USA)", "psp", tamanho=900 * 2**20)
    r["acao"] = {"tipo": "magnet", "magnet": "magnet:?xt=urn:btih:" + "a" * 40}
    tem = busca.resultado("biblioteca", "b1", "Anguna", "gba")
    monkeypatch.setattr(busca, "pesquisar", lambda paths, t: {"resultados": [r, tem], "fontes": {"prowlarr": "ok"}})
    ponte = painel.Ponte(p, qbt=Q())
    res = painel.executar("buscar", {"texto": "daxter"}, paths=p, ponte=ponte)
    assert res["ok"] and {x["titulo"] for x in res["resultados"]} == {"Daxter (USA)", "Anguna"}
    i_dax = next(x["i"] for x in res["resultados"] if x["titulo"] == "Daxter (USA)")
    i_tem = next(x["i"] for x in res["resultados"] if x["tem"])
    assert painel.executar("buscar_baixar", {"i": i_tem}, paths=p, ponte=ponte)["erro"].startswith("Esse já está")
    assert painel.executar("buscar_baixar", {"i": i_dax}, paths=p, ponte=ponte)["ok"]
    assert painel.executar("buscar_baixar", {"i": i_dax}, paths=p, ponte=ponte)["texto"].startswith("Já pedido")
    pedidos = json.loads((p.data / "pedidos-painel.json").read_text())
    assert [x["r"]["titulo"] for x in pedidos] == ["Daxter (USA)"]


def test_busca_expirada(tmp_path):
    p = get_paths(tmp_path).ensure()
    assert painel.executar("buscar_baixar", {"i": 0}, paths=p, ponte=painel.Ponte(p, qbt=Q()))["erro"].startswith("A busca expirou")


def test_bot_executa_o_pedido_do_painel(tmp_path, monkeypatch):
    from dc import bot
    p = get_paths(tmp_path).ensure()
    x = bot.Bot(p, "T")
    x.cfg["notify_chat"] = 9
    x.sent = []
    x.send = lambda chat, t, *a, **k: x.sent.append(t)
    feitos = []
    monkeypatch.setattr(x, "_baixar_resultado", lambda uid, chat, r, d: feitos.append((r["titulo"], d)) or "Adicionado (psp): Daxter")
    (p.data / "pedidos-painel.json").write_text(json.dumps([{"r": {"titulo": "Daxter", "rid": "1"}, "em": 0}]))
    x.notify_dispositivos()
    assert feitos == [("Daxter", "deck")] and "Pelo painel do Deck: Adicionado" in x.sent[0]
    assert not (p.data / "pedidos-painel.json").exists()


def test_telas_20_no_painel(tmp_path):
    p = get_paths(tmp_path).ensure()
    ponte = painel.Ponte(p, qbt=Q())
    r = painel.executar("desejos_mudar", {"texto": "ghost of sparta"}, paths=p, ponte=ponte)
    assert r["ok"] and r["itens"] == ["ghost of sparta"]
    assert painel.executar("desejos_mudar", {"texto": "ghost of sparta", "tirar": True}, paths=p, ponte=ponte)["itens"] == []
    assert painel.executar("resumo", {}, paths=p, ponte=ponte)["texto"].startswith("Resumo da semana")
    assert painel.executar("viagem", {}, paths=p, ponte=ponte) == {"ok": True, "ativa": False, "texto": ""}


def test_contrato_do_painel_versionado(tmp_path):
    p = get_paths(tmp_path).ensure()
    ponte = painel.Ponte(p, qbt=Q())
    assert painel.executar("desejos", {"_api": painel.API_PAINEL}, paths=p, ponte=ponte)["ok"]
    r = painel.executar("desejos", {"_api": 1}, paths=p, ponte=ponte)
    assert not r["ok"] and "versões diferentes" in r["erro"]
    assert painel.executar("desejos", {}, paths=p, ponte=ponte)["ok"]  # chamada antiga sem versão continua valendo
