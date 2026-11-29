"""Commander Universal (2.0 §6/§7/§23/§24): aparelhos, biblioteca única, estados, o que jogar e surpresa."""
import json
import random
from datetime import datetime, timezone

import pytest

from dc import universal as U
from dc.paths import get_paths

AGORA = 1_800_000_000.0


@pytest.fixture
def paths(tmp_path):
    p = get_paths(tmp_path / "dc").ensure()
    U.gravar_batimento(p, {"id": "deck", "nome": "Steam Deck", "visto": AGORA - 60, "armazenamento":
                           [{"onde": "Interno", "livre_gb": 100, "total_gb": 512}], "bateria": 80, "jogos": [
        {"titulo": "God of War - Chains of Olympus", "console": "psp", "caminho": "/r/gow.iso", "game_id": "psp-gow"},
        {"titulo": "Devil May Cry 3", "console": "ps2", "caminho": "/r/dmc3.iso", "game_id": "ps2-dmc3"},
        {"titulo": "Okami", "console": "ps2", "caminho": "/r/okami.iso", "game_id": "ps2-okami"}]})
    U.gravar_batimento(p, {"id": "rg505", "nome": "Anbernic RG505", "visto": AGORA - 3 * 3600, "jogos": [
        {"titulo": "God of War - Chains of Olympus", "console": "psp", "caminho": "SD/PSP/gow.iso"},
        {"titulo": "Pokemon Fire Red", "console": "gba", "caminho": "SD/GBA/fr.gba"}]})
    return p


_BIB = U.biblioteca


def bib(p, **kw):
    return _BIB(p, ultimas=kw.get("ultimas", {}), agora=AGORA)


def test_mesmo_jogo_em_dois_aparelhos_e_uma_linha(paths):
    gow = [x for x in bib(paths) if "Olympus" in x["titulo"]]
    assert len(gow) == 1 and set(gow[0]["aparelhos"]) == {"deck", "rg505"}
    assert len(bib(paths)) == 4


def test_offline_mostra_ultima_comunicacao(paths):
    ds = {d["id"]: d for d in U.dispositivos(paths, AGORA)}
    assert ds["deck"]["online"] and not ds["rg505"]["online"]
    txt = U.texto_dispositivos(paths, AGORA)
    assert "Steam Deck — ligado" in txt and "Anbernic RG505 — desligado (visto há 3 h)" in txt


def test_id_de_aparelho_estranho_e_recusado(paths):
    with pytest.raises(ValueError):
        U.gravar_batimento(paths, {"id": "../../etc", "jogos": []})


def test_marcar_estado_e_filtros(paths):
    assert U.marcar(paths, "okami", "zerei")[0] == "Okami: Concluído."
    assert U.marcar(paths, "devil may cry 3", "quero jogar")[0] == "Devil May Cry 3: Quero jogar."
    itens = bib(paths)
    assert [x["titulo"] for x in U.filtrar(itens, "zerados")] == ["Okami"]
    assert [x["titulo"] for x in U.filtrar(itens, "rg505 gba")] == ["Pokemon Fire Red"]
    assert [x["titulo"] for x in U.filtrar(itens, "duplicados")] == ["God of War - Chains of Olympus"]
    msg, cands = U.marcar(paths, "god", "xyz")
    assert "Estados:" in msg and not cands


def test_ambiguo_pede_escolha(paths):
    U.gravar_batimento(paths, {"id": "pc", "visto": AGORA, "jogos": [{"titulo": "God of War", "console": "pc"}]})
    msg, cands = U.marcar(paths, "god", "zerado")
    assert msg == "Qual deles?" and len(cands) == 2
    assert U.marcar(paths, "god of war", "zerado")[0] == "God of War: Concluído."  # nome exato não pergunta


def test_jogado_recentemente_vira_em_andamento_mas_nunca_abandonado_sozinho(paths):
    recente = datetime.fromtimestamp(AGORA - 2 * 86400, timezone.utc)
    velho = datetime.fromtimestamp(AGORA - 400 * 86400, timezone.utc)
    itens = {x["titulo"]: x for x in bib(paths, ultimas={"ps2-dmc3": recente, "ps2-okami": velho})}
    assert itens["Devil May Cry 3"]["estado"] == "jogando"
    assert itens["Okami"]["estado"] is None  # um ano parado NÃO vira abandonado


def test_o_que_jogar_prioriza_andamento_e_ignora_zerados(paths, monkeypatch):
    U.marcar(paths, "okami", "zerado")
    U.marcar(paths, "pokemon", "quero")
    recente = datetime.fromtimestamp(AGORA - 86400, timezone.utc)
    monkeypatch.setattr(U, "biblioteca", lambda p, **k: bib(p, ultimas={"ps2-dmc3": recente}))
    sug = [x["titulo"] for x in U.o_que_jogar(paths, rng=random.Random(1))]
    assert sug[0] == "Devil May Cry 3" and sug[1] == "Pokemon Fire Red" and "Okami" not in sug


def test_surpresa_respeita_filtro_e_nao_sorteia_zerado(paths, monkeypatch):
    monkeypatch.setattr(U, "biblioteca", lambda p, **k: bib(p))
    U.marcar(paths, "okami", "zerado")
    for s in range(20):
        x = U.surpresa(paths, "ps2", rng=random.Random(s))
        assert x["titulo"] == "Devil May Cry 3"
    assert U.surpresa(paths, "n64") is None


def test_batimento_do_deck_ignora_escondidos(paths, tmp_path):
    (paths.data / "launch-map.json").write_text(json.dumps({
        "a": {"title": "A", "console": "psp", "rom": "/x/a.iso"},
        "b": {"title": "B", "console": "psp", "rom": "/x/b.iso", "removed": True}}))
    b = U.batimento_deck(paths, raizes=[("Interno", tmp_path)], agora=AGORA)
    assert [j["titulo"] for j in b["jogos"]] == ["A"] and b["armazenamento"][0]["onde"] == "Interno"


@pytest.mark.parametrize("frase,cmd", [
    ("Quais aparelhos estão ligados?", "/dispositivos"),
    ("quanto espaço tenho no RG505?", "/dispositivos"),
    ("o que eu deveria jogar agora?", "/oquejogar"),
    ("Escolhe um jogo de PSP em português para eu jogar agora", "/surpresa psp portugues"),
    ("me surpreende", "/surpresa"),
    ("zerei o Okami", "/marcar okami = zerei"),
    ("god of war", None),
    ("ps2", None),
])
def test_linguagem_natural(frase, cmd):
    assert U.intencao(frase) == cmd


def _bot(paths):
    from dc import bot
    x = bot.Bot(paths, "T")
    x.cfg["allowed"] = [1]
    x.calls = []
    x.call = lambda method, **kw: x.calls.append((method, kw)) or []
    return x


def test_bot_comandos_universais(paths, monkeypatch):
    monkeypatch.setattr(U, "batimento_deck", lambda p: {"id": "deck", "nome": "Steam Deck", "jogos": []})
    x = _bot(paths)
    assert "Anbernic RG505" in x.handle(1, 9, "/dispositivos")
    assert "Pokemon Fire Red" in x.handle(1, 9, "/meusjogos rg505")
    assert x.handle(1, 9, "/marcar pokemon fire red = zerado") == "Pokemon Fire Red: Concluído."
    assert "Pokemon Fire Red" in x.handle(1, 9, "/zerados")
    assert x.handle(1, 9, "/surpresa n64").startswith("Nenhum jogo")


def test_bot_frase_comum_vira_comando(paths, monkeypatch):
    x = _bot(paths)
    ran = []
    monkeypatch.setattr(x, "handle", lambda uid, chat, cmd: ran.append(cmd) or "ok")
    x.handle_message({"from": {"id": 1}, "chat": {"id": 9}, "text": "quais aparelhos estão ligados?"})
    assert ran == ["/dispositivos"]


def test_instalar_no_rg505_fila_e_aviso(paths):
    msg, _ = U.pedir_instalacao(paths, "rg505", "okami", agora=AGORA)
    assert msg.startswith("Na fila do RG505: Okami (atenção: roda no RG505, mas o desempenho depende do jogo")  # PS2: vai, com aviso
    assert U.pedir_instalacao(paths, "rg505", "okami")[0] == "Okami já está na fila do RG505."
    assert "já está no RG505" in U.pedir_instalacao(paths, "rg505", "god of war chains of olympus")[0]
    assert "entre os jogos do Deck" in U.pedir_instalacao(paths, "rg505", "pokemon fire red")[0]  # só no RG505
    (j,) = U.pendentes(paths, "rg505")
    assert j["origem"] == "/r/okami.iso" and j["console"] == "ps2"
    U.concluir(paths, "rg505", j["id"], True)
    assert U.pendentes(paths, "rg505") == [] and U.avisos(paths, "rg505") == ["RG505: Okami instalado."]
    assert U.avisos(paths, "rg505") == []  # avisa uma vez só


def test_frase_instalar():
    assert U.intencao("instala o Okami no RG505") == "/instalar okami = rg505"


def test_switch_nao_vai_para_o_rg505(paths):
    U.gravar_batimento(paths, {"id": "deck", "visto": AGORA, "jogos": [{"titulo": "Zelda", "console": "switch", "caminho": "/z.nsp"}]})
    assert "não roda Switch" in U.pedir_instalacao(paths, "rg505", "zelda")[0]


def test_encaminhamento_espera_o_download_chegar(paths):
    U.encaminhar_depois(paths, "Daxter (USA)", "psp", ["rg505"])
    assert U.processar_encaminhamentos(paths) == []  # ainda não está no Deck: espera
    U.gravar_batimento(paths, {"id": "deck", "visto": AGORA, "jogos": [
        {"titulo": "Daxter (USA)", "console": "psp", "caminho": "/r/daxter.iso"}]})
    msgs = U.processar_encaminhamentos(paths)
    assert msgs and msgs[0].startswith("Na fila do RG505: Daxter")
    assert U.processar_encaminhamentos(paths) == []  # não pede duas vezes


def test_so_catalogo_nao_tem_aparelho(paths):
    assert U.so_catalogo(paths, "Red Dead Redemption 2", "pc") == "Red Dead Redemption 2 entrou no catálogo, sem baixar nada."
    assert U.so_catalogo(paths, "Red Dead Redemption 2", "pc").endswith("já está no catálogo.")
    x = U.achar(bib(paths), "red dead")[0]
    assert x["aparelhos"] == {}


def test_alertas_avisam_uma_vez_e_avisam_quando_resolve(paths):
    U.gravar_batimento(paths, {"id": "rg505", "nome": "Anbernic RG505", "visto": AGORA, "jogos": [],
                               "problemas": ["Daijishō sem permissão para uma pasta"]})
    assert U.alertas(paths, AGORA) == ["⚠️ Anbernic RG505: Daijishō sem permissão para uma pasta"]
    assert U.alertas(paths, AGORA + 60) == []
    U.gravar_batimento(paths, {"id": "rg505", "nome": "Anbernic RG505", "visto": AGORA + 120, "jogos": []})
    assert U.alertas(paths, AGORA + 180) == ["✅ Resolvido — Anbernic RG505: Daijishō sem permissão para uma pasta"]


def test_desligado_so_vira_alerta_depois_de_um_dia(paths):
    assert not [m for m in U.alertas(paths, AGORA) if "sem notícia" in m]  # RG505 visto há 3 h
    assert [m for m in U.alertas(paths, AGORA + 2 * 86400) if "Anbernic RG505: sem notícia" in m]


def test_saude_lista_por_aparelho(paths):
    t = U.texto_saude(paths, AGORA, deck_problemas=["backup: velho"])
    assert "⚠️ Steam Deck" in t and "• backup: velho" in t and "⚠️ Anbernic RG505" in t


def test_colecoes_por_estado(paths):
    lm = {"a": {"title": "Okami", "console": "ps2", "rom": "/r/okami.iso"},
          "b": {"title": "Devil May Cry 3", "console": "ps2", "rom": "/r/dmc3.iso"},
          "c": {"title": "Sem atalho", "console": "ps2", "rom": "/r/x.iso"}}
    done = {"a": {"appid": 111}, "b": {"appid": 222}}
    assert U.colecoes_por_estado(paths.data, lm, done) == {}  # nada marcado: nenhuma coleção
    U.gravar_batimento(paths, {"id": "deck", "visto": AGORA, "jogos": [
        {"titulo": "Okami", "console": "ps2", "caminho": "/r/okami.iso"},
        {"titulo": "Devil May Cry 3", "console": "ps2", "caminho": "/r/dmc3.iso"}]})
    U.marcar(paths, "okami", "zerado")
    U.marcar(paths, "okami", "favorito")
    U.marcar(paths, "devil may cry 3", "pausado")
    c = U.colecoes_por_estado(paths.data, lm, done)
    assert c == {"Jogando agora": [222], "Quero jogar": [], "Zerados": [111], "Favoritos": [111]}


def test_pc_aparece_como_anfitriao_de_streaming(paths):
    U.gravar_batimento(paths, {"id": "pc", "nome": "PC", "visto": AGORA, "jogos": [],
                               "streaming": {"sunshine": False, "gpus": ["RTX 3050"], "encoder": "quicksync"},
                               "problemas": ["Sunshine parado: streaming do PC indisponível"]})
    t = U.texto_dispositivos(paths, AGORA)
    assert "PC — ligado" in t and "Streaming: Sunshine parado · RTX 3050 · encoder quicksync" in t
    assert any("Sunshine parado" in m for m in U.alertas(paths, AGORA))



def test_mesmo_console_com_nomes_diferentes_e_uma_linha(tmp_path):
    """Falha real 29/11/2026: Deck chama de sms, RG505 de mastersystem; o Sonic aparecia duas vezes."""
    p = get_paths(tmp_path / "dc").ensure()
    U.gravar_batimento(p, {"id": "deck", "visto": AGORA, "jogos": [{"titulo": "Sonic The Hedgehog", "console": "sms", "caminho": "/r/s.sms"}]})
    U.gravar_batimento(p, {"id": "rg505", "visto": AGORA, "jogos": [{"titulo": "Sonic The Hedgehog", "console": "mastersystem", "caminho": "/sd/s.sms"}]})
    b = U.biblioteca(p, ultimas={}, agora=AGORA)
    assert len(b) == 1 and set(b[0]["aparelhos"]) == {"deck", "rg505"} and b[0]["console"] == "mastersystem"
