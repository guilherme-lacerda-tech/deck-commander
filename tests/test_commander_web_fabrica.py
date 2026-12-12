import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from dc import commander_web as cw, fabrica_status
from dc.native import status_deck, vigia, fila, worker_ia


def _paths(tmp_path):
    p = SimpleNamespace(config=tmp_path / "cfg", state=tmp_path / "st", data=tmp_path / "data")
    for d in (p.config, p.state, p.data):
        d.mkdir()
    return p


def test_fabrica_get_e_pedidos_permitidos(tmp_path):
    P = _paths(tmp_path)
    assert cw.fabrica(P, "GET", {})[1]["disponivel"] is False
    (P.state / "fabrica_status.json").write_text(json.dumps({"ts": time.time() - 60, "ias": []}), "utf-8")
    cod, d = cw.fabrica(P, "GET", {})
    assert cod == 200 and d["disponivel"] and 50 < d["idade_s"] < 120
    assert cw.fabrica(P, "POST", {"acao": "rm -rf"})[0] == 403
    assert cw.fabrica(P, "POST", {"acao": "pausar", "slot": "ollama"})[0] == 200
    linha = json.loads((P.state / "fabrica_pedidos.jsonl").read_text("utf-8"))
    assert linha["acao"] == "pausar" and linha["slot"] == "ollama"


def test_agente_pc_so_por_tunel_local(tmp_path):
    P = _paths(tmp_path)
    assert cw._agente(P) is None
    (P.config / "commander-web.json").write_text(json.dumps({"agente_pc_token": "t", "agente_pc": "http://10.0.0.5:8767"}))
    assert cw._agente(P) is None  # endereço de rede recusado
    (P.config / "commander-web.json").write_text(json.dumps({"agente_pc_token": "t"}))
    assert cw._agente(P) == ("http://127.0.0.1:8767", "t")
    with pytest.raises(OSError):
        cw._pc(P, "GET", "/fontes", timeout=0.5)  # ninguém escutando: erro claro, sem travar


def test_pedidos_web_aplicados_no_pc(tmp_path):
    feitos = status_deck.aplicar_pedidos(tmp_path, [{"acao": "pausar", "slot": "ps4"}, {"acao": "pausar"}])
    assert worker_ia.pausados(tmp_path) == {"ollama", "ps4", "nuvem"} and len(feitos) == 2
    status_deck.aplicar_pedidos(tmp_path, [{"acao": "retomar", "slot": "nuvem"}])
    assert worker_ia.pausados(tmp_path) == {"ollama", "ps4"}
    paths = SimpleNamespace(state=tmp_path / "estado")
    t = fila.pedir(paths, "p", "e", "X-v1", prioridade=1, recurso_preferido="ps4")
    status_deck.aplicar_pedidos(tmp_path, [{"acao": "prioridade", "tarefa": t["id"], "valor": 40}])
    assert fila.listar(paths)[0]["prioridade"] == 40
    assert "pedido_web" in (tmp_path / "avisos_pendentes.jsonl").read_text("utf-8")


def test_vigia_bloqueia_repeticao_e_avisa_uma_vez(tmp_path, monkeypatch):
    import dc.native.planejador_aberto as pa
    (tmp_path / "planejamento").mkdir()
    agora = time.time()
    with (tmp_path / "metricas.jsonl").open("w") as f:
        for i in range(13):
            f.write(json.dumps({"tipo": "ia_local", "ts": agora - 100 - i, "equipamento": "ollama", "etapa": f"PLAN-A-C1-v{i}",
                                "passou": False}) + "\n")
    (tmp_path / "planejamento" / "planejamento.jsonl").write_text(json.dumps({"ts": agora - 10, "tipo": "plano_enfileirado"}) + "\n")
    a = vigia.verificar(tmp_path, agora=agora)
    assert [x["tipo"] for x in a] == ["repeticao_improdutiva"]
    ev = (tmp_path / "planejamento" / "planejamento.jsonl").read_text("utf-8")
    assert '"criterio_bloqueado"' in ev and "PLAN-A-C1" in ev
    assert vigia.verificar(tmp_path, agora=agora + 10) == []  # não repete


def test_vigia_planejador_parado_e_slot_ocioso(tmp_path):
    (tmp_path / "planejamento").mkdir()
    agora = time.time()
    (tmp_path / "planejamento" / "planejamento.jsonl").write_text(json.dumps({"ts": agora - 4000, "tipo": "x"}) + "\n")
    paths = SimpleNamespace(state=tmp_path / "estado")
    fila.pedir(paths, "p", "e", "B-v1", recurso_preferido="ps4")
    tipos = {x["tipo"]: x["urgente"] for x in vigia.verificar(tmp_path, agora=agora)}
    assert tipos.get("planejador_parado") is True and tipos.get("slot_ocioso") is True


class Bot:
    def __init__(self, st):
        self.cfg, self.paths, self.enviadas = {"notify_chat": 1}, SimpleNamespace(state=st), []

    def send(self, chat, texto):
        self.enviadas.append(texto)


def test_notificacoes_urgentes_na_hora_e_resto_agrupado(tmp_path):
    b = Bot(tmp_path)
    linhas = [{"texto": "worker parado", "urgente": True}] + [{"texto": f"micro {i}"} for i in range(20)]
    (tmp_path / "fabrica_avisos.jsonl").write_text("".join(json.dumps(l) + "\n" for l in linhas))
    fabrica_status.notificar(b, agora=10_000)
    assert b.enviadas[0] == "🚨 worker parado" and len(b.enviadas) == 2 and "+5 anteriores" in b.enviadas[1]
    (tmp_path / "fabrica_avisos.jsonl").write_text(json.dumps({"texto": "outro"}) + "\n")
    fabrica_status.notificar(b, agora=10_100)  # dentro das 2 h: espera o próximo resumo
    assert len(b.enviadas) == 2 and "outro" in (tmp_path / "fabrica_avisos.jsonl").read_text("utf-8")


def test_agente_arquivos_valida_fontes_e_destino(tmp_path, monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location("ag", Path(__file__).resolve().parents[1] / "tools" / "pc" / "agente_arquivos.py")
    ag = importlib.util.module_from_spec(spec); spec.loader.exec_module(ag)
    monkeypatch.setattr(ag, "ESTADO", tmp_path / "t.json")
    (tmp_path / "src" / "d").mkdir(parents=True)
    (tmp_path / "src" / "d" / "a.bin").write_bytes(b"x" * 10)
    c = {"token": "k", "fontes": {"s": str(tmp_path / "src")}}
    assert [i["nome"] for i in ag.listar(c, "s", "")["itens"]] == ["d"]
    with pytest.raises(ValueError):
        ag.listar(c, "s", "../")
    with pytest.raises(ValueError):
        ag.criar(c, {"itens": [{"fonte": "s", "caminho": "d"}], "destino": "/etc/x"})
    t = ag.criar(c, {"itens": [{"fonte": "s", "caminho": "d"}], "destino": "/home/deck/x"})
    assert t["arquivos"][0]["rel"] == "d/a.bin" and t["bytes"] == 10 and t["estado"] == "fila"
    assert ag.acao(t["id"], "pausar")["estado"] == "pausada" and ag.acao(t["id"], "retomar")["estado"] == "fila"


def _cfg_pkg(P, monkeypatch, tmp_path):
    acervo = tmp_path / "acervo"; acervo.mkdir()
    monkeypatch.setattr(cw, "_pkg", lambda paths: (None, {"acervo": str(acervo), "biblioteca": {"ps4": str(tmp_path / "ps4"), "ps3": str(tmp_path / "ps3")}}))
    return acervo


def test_app_android_publica_e_recusa_versao_menor(tmp_path):
    from dc import app_android
    P = _paths(tmp_path)
    apk = tmp_path / "a.apk"; apk.write_bytes(b"PK" + b"x" * 100)
    i = app_android.publicar(P, apk, 8, "0.5.0", "teste")
    assert i["versionCode"] == 8 and i["url"] == "/app/commander.apk" and len(i["sha256"]) == 64
    with pytest.raises(ValueError):
        app_android.publicar(P, apk, 8, "0.5.0")
    assert "App Android 0.5.0" in (P.state / "fabrica_avisos.jsonl").read_text("utf-8")
    assert cw.rotear(P, "GET", "/v1/web/app", {}, {})[1]["android"]["versionName"] == "0.5.0"


def test_celular_envia_em_blocos_retoma_e_confere_hash(tmp_path, monkeypatch):
    import hashlib, io
    P = _paths(tmp_path)
    acervo = _cfg_pkg(P, monkeypatch, tmp_path)
    dados = b"abc" * 1000
    sha = hashlib.sha256(dados).hexdigest()
    q = {"fonte": "acervo", "caminho": "", "nome": "foto.bin", "total": str(len(dados)), "sha256": sha, "id": "t1"}
    r = cw.receber_bloco(P, q | {"offset": "0"}, io.BytesIO(dados[:1000]).read, 1000, "celular")
    assert r == {"ok": True, "feito": 1000}
    r = cw.receber_bloco(P, q | {"offset": "0"}, io.BytesIO(dados[:1000]).read, 1000, "celular")  # reenvio: recusa e diz onde parou
    assert r["ok"] is False and r["feito"] == 1000
    r = cw.receber_bloco(P, q | {"offset": "1000"}, io.BytesIO(dados[1000:]).read, 2000, "celular")
    assert r["concluido"] and (acervo / "foto.bin").read_bytes() == dados
    assert cw.transferencias_celular(P)[0]["estado"] == "concluida"
    ruim = q | {"nome": "x.bin", "sha256": "0" * 64, "offset": "0"}
    assert cw.receber_bloco(P, ruim, io.BytesIO(dados).read, len(dados), "celular")["ok"] is False
    assert not (acervo / "x.bin").exists() and not (acervo / "x.bin.dc-parcial").exists()
    for nome in ("../fora", "a/b", ""):
        with pytest.raises(ValueError):
            cw.destino_upload(P, q | {"nome": nome})
    with pytest.raises(ValueError):
        cw.destino_upload(P, q | {"caminho": "../../"})


def test_transferencias_aparecem_mesmo_com_pc_desligado(tmp_path, monkeypatch):
    P = _paths(tmp_path)
    cw._reg_celular(P, "c1", estado="concluida", direcao="celular->deck", destino="/x", bytes=1, feito=1)
    cod, d = cw.transferencias(P, "GET", "/v1/web/transferencias", {})
    assert cod == 200 and d["transferencias"][0]["id"] == "c1" and "PC indisponível" in d["pc_erro"]


def test_avisos_historico_unico(tmp_path):
    P = _paths(tmp_path)
    (P.state / "avisos_historico.jsonl").write_text(json.dumps({"ts": 10, "texto": "a"}) + "\n" + json.dumps({"ts": 20, "texto": "b"}) + "\n")
    (P.state / "fabrica_avisos.jsonl").write_text(json.dumps({"ts": 20, "texto": "b"}) + "\n" + json.dumps({"ts": 30, "texto": "c", "urgente": True}) + "\n")
    d = cw.avisos(P, desde=15)
    assert [a["texto"] for a in d["avisos"]] == ["b", "c"]


def test_equipamentos_posix_bloqueia_travessia():
    import importlib.util
    spec = importlib.util.spec_from_file_location("eq", Path(__file__).resolve().parents[1] / "tools" / "pc" / "equipamentos.py")
    eq = importlib.util.module_from_spec(spec); spec.loader.exec_module(eq)
    assert eq.dentro_posix("/sdcard", "Download/a") == "/sdcard/Download/a"
    for rel in ("../etc", "Download/../../etc"):
        with pytest.raises(ValueError):
            eq.dentro_posix("/sdcard", rel)
