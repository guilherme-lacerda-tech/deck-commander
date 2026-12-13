"""Recebimento automático (fontes autorizadas + distribuidor Telegram) e entrega ao destino escolhido."""
import hashlib
import json
import re
from pathlib import Path

import pytest

from dc import api, catalogo_autorizado as CA, catalogo_downloads as CD, entregas_destino as ED, play
from dc import telegram_catalogo as TC, telegram_entregas as TE, transferir, universal as U, bibliotecas as B
from dc.arquivo_json import gravar, ler
from dc.paths import get_paths
from dc.store import Store


def bencode(v):
    if isinstance(v, bytes):
        return str(len(v)).encode() + b":" + v
    if isinstance(v, int):
        return b"i" + str(v).encode() + b"e"
    if isinstance(v, dict):
        return b"d" + b"".join(bencode(k) + bencode(v[k]) for k in sorted(v)) + b"e"
    raise TypeError


PAYLOAD = b"NES\x1a" + bytes(12) + b"homebrew autorizado"


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    monkeypatch.setenv("DC_ROOT", str(tmp_path))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    paths = get_paths().ensure()
    (paths.config / "deck.json").write_text(json.dumps({"roms_root": str(tmp_path / "roms"),
                                                         "downloads_root": str(tmp_path / "downloads")}))
    cat = tmp_path / "built-in.json"
    cat.write_text(json.dumps({"version": 1, "games": []}))
    monkeypatch.setattr(CD, "DEFAULT_CATALOG", cat)
    monkeypatch.setattr(CD, "iniciar", lambda p: None)
    return paths, tmp_path


def fake_github(arquivos: dict, commit="a" * 40, readme=b"- <b>JOGO LIVRE</b> by Autor\n"):
    """GitHub falso: árvore + README + blobs, para o importador não sair da máquina."""
    chamadas = []

    def get(url, timeout=60, limite=10**9):
        chamadas.append(url)
        if url.endswith("/commits/master"):
            return json.dumps({"sha": commit}).encode()
        if "/git/trees/" in url:
            tree = [{"path": n, "type": "blob", "size": len(b), "sha": hashlib.sha1(b).hexdigest()} for n, b in arquivos.items()]
            return json.dumps({"truncated": False, "tree": tree}).encode()
        if url.endswith("/README.md"):
            return readme
        nome = url.rsplit("/", 1)[1]
        return arquivos[nome]
    get.chamadas = chamadas
    return get


FONTE = ({"id": "retrobrews-nes", "repo": "retrobrews/nes-games", "exts": {".nes": "nes"}},)


def importar(paths, arquivos=None, **kw):
    arquivos = arquivos or {"jogolivre.nes": PAYLOAD, "jogolivre.txt": b"licenca", "semlicenca.nes": PAYLOAD + b"x"}
    get = fake_github(arquivos)
    return CA.importar(paths, fontes=FONTE, get=get, **kw), get


# ---------- 1. Recebimento automático ----------

def test_importador_calcula_hash_exige_licenca_e_fixa_commit(ctx):
    paths, _ = ctx
    rel, _ = importar(paths)
    assert rel["fontes"]["retrobrews-nes"]["sem_licenca"] == 1
    itens = CA.carregar(paths)
    assert len(itens) == 1
    it = itens[0]
    assert it["id"] == "rb-nes-jogolivre" and it["titulo"] == "Jogo Livre" and it["console"] == "nes"
    assert it["sha256"] == hashlib.sha256(PAYLOAD).hexdigest() and it["size"] == len(PAYLOAD)
    assert "/" + "a" * 40 + "/" in it["url"]  # commit fixado: o conteúdo não muda por baixo
    assert it["source_url"].endswith("/jogolivre.txt")
    # a pesquisa do Commander já mostra a edição, sem cadastro manual
    assert [x["id"] for x in CD.pesquisar(paths, "Jogo Livre", "nes")] == ["rb-nes-jogolivre"]


def test_importador_reaproveita_conferidos_e_nao_baixa_de_novo(ctx):
    paths, _ = ctx
    importar(paths)
    _, get = importar(paths)
    assert not any(u.endswith(".nes") for u in get.chamadas)


def test_importador_recusa_tamanho_divergente_e_catalogo_alterado(ctx):
    paths, _ = ctx
    arquivos = {"jogolivre.nes": PAYLOAD, "jogolivre.txt": b"l"}
    get = fake_github(arquivos)
    def mentiroso(url, timeout=60, limite=10**9):
        b = get(url, timeout, limite)
        return b + b"!" if url.endswith(".nes") else b
    rel = CA.importar(paths, fontes=FONTE, get=mentiroso)
    assert rel["recusados"] == 1 and CA.carregar(paths) == []
    importar(paths)
    d = ler(CA.arquivo(paths), {})
    d["games"][0]["url"] = "https://evil.example/x.nes"  # fora da fonte autorizada
    gravar(CA.arquivo(paths), d)
    assert CA.carregar(paths) == []


def test_fonte_fora_do_ar_mantem_o_que_ja_foi_conferido(ctx):
    paths, _ = ctx
    importar(paths)
    def fora(url, timeout=60, limite=10**9):
        raise OSError("sem rede")
    rel = CA.importar(paths, fontes=FONTE, get=fora)
    assert rel["fontes"]["retrobrews-nes"]["erro"] == "OSError"
    assert len(CA.carregar(paths)) == 1


def distribuidor(paths):
    lib = B.salvar(paths, {"nome": "Bot próprio", "tipo": "telegram", "conversa": "123456789", "plataforma": "nes"})
    cfg = paths.config / "telegram-catalog-transport.json"
    cfg.write_text(json.dumps({"version": 1, "entregas": [], "distribuidores": [
        {"id": "meubot", "biblioteca": lib["id"], "conversa": "123456789", "comando_modelo": "/get {catalogo_id}"}]}))
    return lib


def test_distribuidor_vale_para_qualquer_edicao_autorizada_sem_hash_por_jogo(ctx):
    paths, _ = ctx
    importar(paths)
    lib = distribuidor(paths)
    fonte, item = TC.resolver(paths, "meubot.rb-nes-jogolivre")
    assert fonte["comando"] == "/get rb-nes-jogolivre" and fonte["torrent_sha256"] is None
    assert item["sha256"] == hashlib.sha256(PAYLOAD).hexdigest()
    ofertas = TC.ofertas(paths, lib, {"titulo": "Jogo Livre", "plataforma": "nes"})
    assert [o["id"] for o in ofertas] == ["meubot.rb-nes-jogolivre"] and ofertas[0]["fingerprint"]
    with pytest.raises(ValueError):  # item que não é de fonte autorizada
        TC.resolver(paths, "meubot.jogo-comercial")
    with pytest.raises(ValueError):  # distribuidor não cadastrado
        TC.resolver(paths, "outro.rb-nes-jogolivre")


def test_descritor_de_distribuidor_confere_estrutura_e_usa_infohash_calculado(ctx):
    paths, _ = ctx
    importar(paths)
    distribuidor(paths)
    fonte, item = TC.resolver(paths, "meubot.rb-nes-jogolivre")
    info = {b"name": item["filename"].encode(), b"length": len(PAYLOAD), b"piece length": 16384,
            b"pieces": hashlib.sha1(PAYLOAD).digest()}
    raw = bencode({b"info": info})
    assert TC.validar_descritor(raw, fonte, item) == hashlib.sha1(bencode(info)).hexdigest()
    errado = bencode({b"info": {**info, b"length": len(PAYLOAD) + 1}})
    with pytest.raises(ValueError):
        TC.validar_descritor(errado, fonte, item)


def test_painel_cadastra_distribuidor_validado(ctx):
    paths, _ = ctx
    importar(paths)
    lib = B.salvar(paths, {"nome": "Bot próprio", "tipo": "telegram", "conversa": "123456789", "plataforma": "nes"})
    ok = TE.post_entregas(paths, {"acao": "salvar_distribuidor", "distribuidor": {
        "id": "meubot", "biblioteca": lib["id"], "conversa": "123456789", "comando_modelo": "/get {catalogo_id}"}})
    assert ok["ok"], ok
    assert ok["distribuidores"][0]["id"] == "meubot"
    ruim = TE.post_entregas(paths, {"acao": "salvar_distribuidor", "distribuidor": {
        "id": "x", "biblioteca": lib["id"], "conversa": "123456789", "comando_modelo": "rm -rf {catalogo_id}"}})
    assert not ruim["ok"]


# ---------- 2. Destino ----------

def test_confirmacao_lista_destinos_compativeis_e_ids_hex(ctx):
    paths, _ = ctx
    importar(paths)
    U.gravar_batimento(paths, {"id": "poco", "nome": "Celular de teste", "tipo": "celular"})
    r = play.acao(paths, {"acao": "preparar_download", "catalogo_id": "rb-nes-jogolivre", "titulo": "Jogo Livre",
                          "console": "nes", "destino": "rg505"})
    c = r["confirmacao"]
    ids = [d["id"] for d in c["destinos"]]
    assert ids[:3] == ["deck", "pc", "rg505"] and "celular:poco" in ids
    assert c["destino_id"] == "rg505" and c["destino"] == "RG505"
    assert isinstance(c["pedido"], str) and len(c["pedido"]) >= 24  # segredo de confirmação, não ID de operação
    x = play.acao(paths, {"acao": "aprovar_download", "pedido": c["pedido"], "destino": "celular:poco"})
    assert x["ok"] and re.fullmatch(r"[0-9a-f]{12}", x["operacao"]) and re.fullmatch(r"[0-9a-f]{12}", x["entrega"])
    store = Store(paths.db)
    try:
        e = store.get(x["entrega"])
        assert e.params["destino"] == "celular" and e.params["aparelho"] == "poco"
        assert e.params["origem_op"] == x["operacao"] and e.params["sha256"] == hashlib.sha256(PAYLOAD).hexdigest()
    finally:
        store.close()


def test_destino_incompativel_ou_forjado_nao_passa(ctx):
    paths, _ = ctx
    importar(paths)
    c = play.acao(paths, {"acao": "preparar_download", "catalogo_id": "rb-nes-jogolivre", "titulo": "Jogo Livre",
                          "console": "nes"})["confirmacao"]
    x = play.acao(paths, {"acao": "aprovar_download", "pedido": c["pedido"], "destino": "celular:intruso"})
    assert not x["ok"]


def instalar(paths, tmp_path, store):
    """Simula o download concluído: arquivo publicado + operação done + Deck com o jogo na biblioteca."""
    rom = tmp_path / "roms" / "nes" / "Jogo Livre" / "Jogo Livre.nes"
    rom.parent.mkdir(parents=True)
    rom.write_bytes(PAYLOAD)
    oid = store.enqueue(CD.TYPE, {"item": {}})
    store.claim(oid)
    store.finish(oid, True, result={"phase": "installed", "files": [str(rom)]})
    (paths.data / "launch-map.json").write_text(json.dumps({"g1": {"title": "Jogo Livre", "console": "nes", "rom": str(rom)}}))
    U.gravar_batimento(paths, {"id": "deck", "nome": "Steam Deck", "tipo": "portátil",
                               "jogos": [{"titulo": "Jogo Livre", "console": "nes", "caminho": str(rom), "game_id": "g1"}]})
    return rom, oid


def pedido(paths, store, destino, **kw):
    return ED.pedir(paths, store, destino=destino, titulo="Jogo Livre", console="nes",
                    sha256=hashlib.sha256(PAYLOAD).hexdigest(), size=len(PAYLOAD), **kw)


def test_espera_download_e_aparelho_sem_gastar_tentativa_e_dedup(ctx):
    paths, tmp_path = ctx
    store = Store(paths.db)
    try:
        origem = store.enqueue(CD.TYPE, {"item": {}})
        eid = pedido(paths, store, "rg505", origem_op=origem)
        assert pedido(paths, store, "rg505", origem_op=origem) == eid  # mesmo destino+conteúdo: uma entrega
        for _ in range(6):
            ED.processar(paths, store)
        op = store.get(eid)
        assert op.state == "pending" and op.attempts == 0 and "download" in ED.estado(store, eid)["mensagem"]
    finally:
        store.close()


def test_rg505_so_conclui_quando_o_agente_confirma(ctx):
    paths, tmp_path = ctx
    store = Store(paths.db)
    try:
        rom, origem = instalar(paths, tmp_path, store)
        eid = pedido(paths, store, "rg505", origem_op=origem)
        ED.processar(paths, store)
        assert store.get(eid).state == "pending"
        fila = ler(U._fila_path(paths, "rg505"), [])
        assert len(fila) == 1 and fila[0]["origem"] == str(rom)
        ED.processar(paths, store)
        assert len(ler(U._fila_path(paths, "rg505"), [])) == 1  # retomar não duplica o job
        fila[0]["estado"] = "copiando"; gravar(U._fila_path(paths, "rg505"), fila)
        ED.processar(paths, store)
        assert store.get(eid).state == "pending"
        fila[0]["estado"] = "feito"; gravar(U._fila_path(paths, "rg505"), fila)
        ED.processar(paths, store)
        assert store.get(eid).state == "done"
    finally:
        store.close()


class AgentePC:
    """Agente de arquivos do PC falso (contrato de tools/pc/agente_arquivos.py: POST/GET /transferencias)."""
    def __init__(self):
        self.lista, self.ligado, self.criadas = [], True, []

    def __call__(self, paths, metodo, caminho, corpo=None, timeout=15):
        if not self.ligado:
            raise OSError("agente de arquivos do PC não respondeu")
        if metodo == "POST":
            t = {"id": f"t{len(self.lista)}", "estado": "fila", "bytes": 10, "feito": 0, "corpo": corpo}
            self.lista.append(t); self.criadas.append(corpo)
            return t
        return {"transferencias": self.lista}


def test_pc_usa_a_camada_compartilhada_e_so_conclui_com_hash_conferido(ctx, monkeypatch):
    from dc import commander_web as W
    paths, tmp_path = ctx
    agente = AgentePC()
    monkeypatch.setattr(W, "_pc", agente)
    store = Store(paths.db)
    try:
        _, origem = instalar(paths, tmp_path, store)
        eid = pedido(paths, store, "pc", origem_op=origem)
        agente.ligado = False  # PC desligado: fica na fila, não falha
        ED.processar(paths, store)
        assert store.get(eid).state == "pending" and not agente.criadas
        agente.ligado = True
        ED.processar(paths, store)
        assert len(agente.criadas) == 1
        c = agente.criadas[0]
        assert c["itens"][0]["dispositivo"] == "deck" and c["destino"] == {"dispositivo": "pc", "fonte": "jogos_pc",
                                                                        "caminho": "Deck Commander"}
        agente.lista[0].update(estado="transferindo", feito=5)
        ED.processar(paths, store)
        assert store.get(eid).state == "pending" and "50%" in ED.estado(store, eid)["mensagem"]
        agente.ligado = False  # caiu no meio: espera, não duplica
        ED.processar(paths, store)
        agente.ligado = True
        assert len(agente.criadas) == 1
        agente.lista[0]["estado"] = "concluida"
        ED.processar(paths, store)
        assert store.get(eid).state == "done" and len(agente.criadas) == 1
    finally:
        store.close()


def test_pc_com_erro_tenta_de_novo_e_depois_falha_avisando(ctx, monkeypatch):
    from dc import commander_web as W
    paths, tmp_path = ctx
    agente = AgentePC()
    monkeypatch.setattr(W, "_pc", agente)
    store = Store(paths.db)
    try:
        _, origem = instalar(paths, tmp_path, store)
        eid = pedido(paths, store, "pc", origem_op=origem)
        for _ in range(ED.MAX_FALHAS + 1):
            ED.processar(paths, store)
            for t in agente.lista:
                t.update(estado="erro", erro="disco cheio")
        assert store.get(eid).state in ("failed", "error")
        assert len(agente.criadas) == ED.MAX_FALHAS
    finally:
        store.close()


def test_conteudo_divergente_no_deck_nao_e_entregue(ctx):
    paths, tmp_path = ctx
    store = Store(paths.db)
    try:
        rom, origem = instalar(paths, tmp_path, store)
        rom.write_bytes(b"X" * len(PAYLOAD))
        eid = pedido(paths, store, "rg505", origem_op=origem)
        ED.processar(paths, store)
        assert store.get(eid).state == "failed" and ler(U._fila_path(paths, "rg505"), []) == []
    finally:
        store.close()


def test_celular_isolado_por_aparelho_e_confirmado_por_sha(ctx):
    paths, tmp_path = ctx
    store = Store(paths.db)
    try:
        _, origem = instalar(paths, tmp_path, store)
        eid = pedido(paths, store, "celular", aparelho="poco", origem_op=origem)
        ED.processar(paths, store)
        assert ED.para_aparelho(store, "outro") == []
        [e] = ED.para_aparelho(store, "poco")
        assert e["id"] == eid and e["extensao"] == ".nes" and e["bytes"] == len(PAYLOAD)
        assert ED.confirmar(store, eid, "outro", e["sha256"], e["bytes"])[0] is False
        assert ED.confirmar(store, eid, "poco", "0" * 64, e["bytes"])[0] is False
        assert store.get(eid).state == "pending"
        assert ED.confirmar(store, eid, "poco", e["sha256"], e["bytes"])[0] is True
        assert store.get(eid).state == "done"
    finally:
        store.close()


def test_api_do_celular_exige_token_e_filtra_pelo_aparelho(ctx):
    paths, tmp_path = ctx
    store = Store(paths.db)
    try:
        _, origem = instalar(paths, tmp_path, store)
        eid = pedido(paths, store, "celular", aparelho="poco", origem_op=origem)
        ED.processar(paths, store)
    finally:
        store.close()
    cod, r = api.rotear(paths, "GET", "/v1/entregas", None, "poco")
    assert cod == 200 and [e["id"] for e in r["entregas"]] == [eid]
    cod, r = api.rotear(paths, "GET", "/v1/entregas", None, "rg505")
    assert cod == 200 and r["entregas"] == []
    cod, _ = api.rotear(paths, "POST", "/v1/entregas/confirmar", {"id": eid, "sha256": "x"}, "poco")
    assert cod == 400
    cod, _ = api.rotear(paths, "POST", "/v1/entregas/confirmar",
                        {"id": eid, "sha256": hashlib.sha256(PAYLOAD).hexdigest(), "bytes": len(PAYLOAD)}, "rg505")
    assert cod == 409
    cod, r = api.rotear(paths, "POST", "/v1/entregas/confirmar",
                        {"id": eid, "sha256": hashlib.sha256(PAYLOAD).hexdigest(), "bytes": len(PAYLOAD)}, "poco")
    assert cod == 200 and r["ok"]


def test_jogo_ja_instalado_vai_ao_destino_sem_novo_download(ctx):
    paths, tmp_path = ctx
    importar(paths)
    item = CD.item_por_id(paths, "rb-nes-jogolivre")
    rom = tmp_path / "roms" / "nes" / item["titulo"] / item["filename"]
    rom.parent.mkdir(parents=True)
    rom.write_bytes(PAYLOAD)
    c = play.acao(paths, {"acao": "preparar_download", "catalogo_id": item["id"], "titulo": item["titulo"],
                          "console": "nes"})["confirmacao"]
    assert c["ja_no_deck"] is True
    x = play.acao(paths, {"acao": "aprovar_download", "pedido": c["pedido"], "destino": "rg505"})
    assert x["ok"] and x["entrega"]
    store = Store(paths.db)
    try:
        assert [o.type for o in store.list()] == [ED.TYPE]  # nenhum download novo
        assert store.get(x["entrega"]).params["rom"] == str(rom)
    finally:
        store.close()


def test_entrega_interrompida_e_retomada(ctx):
    paths, tmp_path = ctx
    store = Store(paths.db)
    try:
        _, origem = instalar(paths, tmp_path, store)
        eid = pedido(paths, store, "rg505", origem_op=origem)
        store.claim(eid)  # processo caiu no meio
        store.mark_interrupted()
    finally:
        store.close()
    store = Store(paths.db)  # "reinício"
    try:
        ED.processar(paths, store)
        assert store.get(eid).state == "pending" and len(ler(U._fila_path(paths, "rg505"), [])) == 1
    finally:
        store.close()


# ---- integração final (pacote COMMANDER_ENTREGA_FINAL): fila RG505 atômica, ids exatos, histórico, celular --------

def test_rg505_pedido_exato_atomico_e_situacoes_distintas(ctx):
    paths, tmp_path = ctx
    store = Store(paths.db)
    try:
        rom, _ = instalar(paths, tmp_path, store)
        [x] = [j for j in U.biblioteca(paths) if j["aparelhos"].get("deck") == str(rom)]
        novo = U.pedir_item(paths, "rg505", x)
        assert novo["situacao"] == "novo" and novo["id"]
        assert U.pedir_item(paths, "rg505", x) == {"situacao": "na_fila", "id": novo["id"]}
        # outro pedido qualquer depois na fila: a entrega acompanha o SEU id, não o último da fila
        fila = ler(U._fila_path(paths, "rg505"), [])
        fila.append({"id": "outro", "chave": "zzz", "titulo": "Outro", "console": "nes", "origem": "/x",
                     "estado": "feito", "criado": 0})
        gravar(U._fila_path(paths, "rg505"), fila)
        assert U.pedido(paths, "rg505", novo["id"])["chave"] == x["chave"]
        assert U.pedir_item(paths, "rg505", dict(x, aparelhos={**x["aparelhos"], "rg505": "/sd/x.nes"}))["situacao"] \
            == "instalado"
        # chamador antigo (bot/API) continua com a mesma resposta
        msg, _ = U.pedir_instalacao(paths, "rg505", "Jogo Livre")
        assert "já está na fila" in msg
    finally:
        store.close()


def test_rg505_erro_do_agente_repede_e_entrega_segue_o_novo_id(ctx):
    paths, tmp_path = ctx
    store = Store(paths.db)
    try:
        _, origem = instalar(paths, tmp_path, store)
        eid = pedido(paths, store, "rg505", origem_op=origem)
        ED.processar(paths, store)
        j1 = ED._res(store.get(eid))["job"]
        U.concluir(paths, "rg505", j1, False, "cartão cheio")
        ED.processar(paths, store)
        r = ED._res(store.get(eid))
        assert store.get(eid).state == "pending" and r["job"] != j1 and r["falhas"] == 1
        U.concluir(paths, "rg505", r["job"], True, "ok")
        ED.processar(paths, store)
        assert store.get(eid).state == "done"
    finally:
        store.close()


def test_limpeza_do_historico_rg505_nunca_tira_pendente(ctx):
    paths, _ = ctx
    antigo = {"id": "p0", "chave": "c0", "titulo": "Antigo", "console": "nes", "origem": "/a", "estado": "pendente"}
    feitos = [{"id": f"f{i}", "chave": f"k{i}", "titulo": "T", "console": "nes", "origem": f"/{i}", "estado": "feito"}
              for i in range(250)]
    gravar(U._fila_path(paths, "rg505"), [antigo] + feitos)
    U.concluir(paths, "rg505", "f249", True)
    fila = ler(U._fila_path(paths, "rg505"), [])
    assert fila[0]["id"] == "p0" and len(fila) == 201 and fila[-1]["id"] == "f249"


def test_celular_so_recebe_se_a_chave_serve_o_mesmo_arquivo(ctx, monkeypatch):
    paths, tmp_path = ctx
    store = Store(paths.db)
    try:
        _, origem = instalar(paths, tmp_path, store)
        outro = tmp_path / "outro.nes"
        outro.write_bytes(b"outro")
        monkeypatch.setattr(api, "arquivo_do_jogo", lambda p, chave: (outro, outro.name))
        eid = pedido(paths, store, "celular", aparelho="poco", origem_op=origem)
        ED.processar(paths, store)
        assert store.get(eid).state == "failed" and ED.para_aparelho(store, "poco") == []
    finally:
        store.close()


def test_entrega_antiga_nao_e_abandonada_por_muitas_operacoes_recentes(ctx):
    paths, tmp_path = ctx
    store = Store(paths.db)
    try:
        _, origem = instalar(paths, tmp_path, store)
        eid = pedido(paths, store, "pc", origem_op=origem)
        for i in range(150):  # muitas operações mais novas de outros tipos
            store.enqueue("outra_coisa", {"i": i})
        assert eid in ED.processar(paths, store)
    finally:
        store.close()


def test_testes_de_entrega_nao_tocam_filas_reais(ctx):
    paths, tmp_path = ctx
    assert str(U._fila_path(paths, "rg505")).startswith(str(tmp_path))
    assert str(transferir.fila_path()).startswith(str(tmp_path))
