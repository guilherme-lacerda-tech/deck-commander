"""Correções achadas com os bots reais no Deck (13/12): sessão concorrente, plataforma no termo, lista paginada,
formato NDS/3DS e botões do Telethon 1.46."""
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from dc import bibliotecas as B, telegram_fontes as TG
from dc.paths import get_paths

PSP = '''"download" - baixar o torrent
"cover" - informações

✅Torrents encontrados: 9✅

God of War - Betrayal [3.8 MB]
/download961 /cover961

God of War - Ghost of Sparta [1.48 GB]
/download697 /cover697
'''
NDS = '''"rate" - alterar a avaliação do jogo
"download" - baixar o jogo

✅Jogos encontrados: 42✅

Advance Wars - Days of Ruin (USA) (En,Fr,Es) 
/download151 /rate151

New Super Mario Bros. (Japan) 
/download7102 /rate7102
'''


@pytest.fixture
def paths(tmp_path, monkeypatch):
    monkeypatch.setenv("DC_ROOT", str(tmp_path))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    return get_paths().ensure()


def test_formato_nds_sem_tamanho_e_com_rate_nao_vira_jogo_falso():
    itens = B.interpretar([{"id": 1, "texto": NDS, "botoes": []}], {}, "nds")
    assert [i["titulo"] for i in itens] == ["Advance Wars - Days of Ruin (USA) (En,Fr,Es)", "New Super Mario Bros. (Japan)"]
    assert [i["cmd_download"] for i in itens] == ["/download151", "/download7102"]
    assert all("rate" not in i["titulo"] for i in itens)


def test_formato_psp_continua_igual():
    itens = B.interpretar([{"id": 1, "texto": PSP, "botoes": []}], {}, "psp")
    assert [(i["titulo"], i["tamanho"], i["cmd_cover"]) for i in itens] == [
        ("God of War - Betrayal", "3.8 MB", "/cover961"), ("God of War - Ghost of Sparta", "1.48 GB", "/cover697")]


def test_biblioteca_salva_com_padrao_antigo_ganha_o_atual():
    assert B._formato_efetivo({"entrada": B._ENTRADA_12_12})["entrada"] == B.FORMATO_PADRAO["entrada"]
    meu = r"(?m)^(?P<titulo>.+)\n(?P<cmd_download>/get\d+)"
    assert B._formato_efetivo({"entrada": meu})["entrada"] == meu  # padrão do dono fica


def test_plataforma_no_fim_do_termo(paths):
    assert B.plataforma_no_termo(paths, "God of War PSP") == ("God of War", "psp")
    assert B.plataforma_no_termo(paths, "God of War ps2") == ("God of War", "ps2")
    assert B.plataforma_no_termo(paths, "God of War") == ("God of War", None)
    assert B.plataforma_no_termo(paths, "PSP") == ("PSP", None)  # só a plataforma não é termo


def _bots(paths):
    for c, p in (("PSP_bot", "psp"), ("PS2_bot", "ps2"), ("NDS_bot", "nds")):
        B.salvar(paths, {"nome": c, "tipo": "telegram", "conversa": c, "plataforma": p})


def test_pesquisa_vai_num_lote_e_respeita_a_plataforma_do_termo(paths, monkeypatch):
    _bots(paths)
    chamadas = []

    def falso(p, op, d=None, timeout=90, espera_sessao=90):
        if op == "pesquisar":
            chamadas.append((op, [d["conversa"]], d["termo"]))
            return {"ok": True, "mensagens": [{"id": 5, "texto": PSP, "botoes": []}]}
        chamadas.append((op, [x["conversa"] for x in d.get("pedidos", [])], d.get("pedidos", [{}])[0].get("termo")))
        return {"ok": True, "resultados": {x["conversa"]: {"ok": True, "mensagens": [
            {"id": 5, "texto": NDS if x["conversa"] == "NDS_bot" else PSP, "botoes": []}]} for x in d["pedidos"]}}
    monkeypatch.setattr(B, "telegram", falso)
    r = B.pesquisar(paths, "God of War")
    assert chamadas[0][0] == "pesquisar_varias" and sorted(chamadas[0][1]) == ["NDS_bot", "PS2_bot", "PSP_bot"]
    assert len(chamadas) == 1  # uma sessão só, não uma por bot
    assert all(f["ok"] for f in r["fontes"].values())
    chamadas.clear()
    r = B.pesquisar(paths, "Mario PSP")  # termo novo + plataforma: só o bot de PSP, com o termo limpo
    assert r["plataforma"] == "psp" and r["termo"] == "Mario"
    assert chamadas == [("pesquisar", ["PSP_bot"], "Mario")]  # um bot só: caminho normal, sem lote
    assert [g["titulo"] for g in r["jogos"] + r["relacionados"]]


def test_um_bot_com_erro_no_lote_nao_derruba_os_outros(paths, monkeypatch):
    _bots(paths)
    monkeypatch.setattr(B, "telegram", lambda p, op, d=None, **k: {"ok": True, "resultados": {
        "PSP_bot": {"ok": True, "mensagens": [{"id": 1, "texto": PSP, "botoes": []}]},
        "PS2_bot": {"ok": False, "erro": "FloodWaitError"}}})
    r = B.pesquisar(paths, "God of War")
    por_nome = {f["nome"]: f for f in r["fontes"].values()}
    assert por_nome["PSP_bot"]["ok"] and por_nome["PSP_bot"]["n"] == 2
    assert not por_nome["PS2_bot"]["ok"] and "FloodWait" in por_nome["PS2_bot"]["erro"]
    assert not por_nome["NDS_bot"]["ok"]  # não veio no lote: falha avisada, sem travar


def test_sessao_ocupada_por_outro_processo_avisa_sem_travar(paths, monkeypatch):
    from dc.lock import OperationLock
    monkeypatch.setattr(B, "_telegram_processo", lambda *a: pytest.fail("não podia abrir a sessão"))
    with OperationLock(Path(paths.state) / "telegram-sessao.lock", "outro", "telegram", timeout=1):
        r = B.telegram(paths, "estado", {}, espera_sessao=0.2)
    assert r["ok"] is False and r["ocupado"]


def test_botoes_do_telethon_novo_e_antigo():
    novo = lambda nome: SimpleNamespace(button=SimpleNamespace(type=type(nome, (), {})()), url=None)
    assert TG._tipo_botao(novo("InlineButtonTypeCallback")) == "callback"
    assert TG._tipo_botao(novo("InlineButtonTypeUrl")) == "url"
    assert TG._tipo_botao(novo("ButtonTypeDefault")) == "texto"
    assert TG._tipo_botao(novo("ButtonTypeRequestPhone")) == "outro"  # nunca compartilha telefone
    antigo = lambda nome: SimpleNamespace(button=type(nome, (), {})(), url=None)
    assert TG._tipo_botao(antigo("KeyboardButtonCallback")) == "callback"
    assert TG._tipo_botao(antigo("KeyboardButton")) == "texto"


def test_paginas_junta_o_texto_das_paginas_seguintes():
    class Botao:
        def __init__(self, t): self.text = t

    class Msg:
        def __init__(self, pag): self.pag = pag
        @property
        def message(self): return f"pagina {self.pag}\n✅Jogos encontrados: 30✅"
        @property
        def buttons(self): return [[Botao(f"-{n}-" if n == self.pag else str(n)) for n in (1, 2, 3)]]
        async def click(self, i, j):
            estado["pag"] = j + 1
            await asyncio.sleep(10)  # bot que não responde ao callback (real): não pode travar

    estado = {"pag": 1}

    class Cli:
        async def get_messages(self, peer, ids): return Msg(estado["pag"])

    async def rodar():
        return await TG._paginas(Cli(), "x", [{"id": 9, "texto": Msg(1).message}], prazo_s=6)
    msgs = asyncio.run(asyncio.wait_for(rodar(), 9))
    assert msgs[0]["paginas"] == 3
    assert "pagina 2" in msgs[0]["texto"] and "pagina 3" in msgs[0]["texto"]


def test_descoberta_reconhece_abreviacoes_dos_bots(paths):
    """13/12: "NSW Torrent Library" ficava fora das candidatas porque só "Switch" era reconhecido."""
    assert B.adivinhar_plataforma(paths, "NSW Torrent Library") == "switch"
    assert B.adivinhar_plataforma(paths, "PS2 Torrent Library") == "ps2"
    assert B.adivinhar_plataforma(paths, "3DS Library") == "3ds"
    assert B.adivinhar_plataforma(paths, "Xbox 360 Torrent Library") == "x360"
