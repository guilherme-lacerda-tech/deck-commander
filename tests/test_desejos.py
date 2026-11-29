"""Lista de desejos com radar (2.0 §29)."""
from dc import desejos as D
from dc.paths import get_paths

T0 = 1_800_000_000.0


def busca_falsa(respostas):
    chamadas = []

    def pesquisar(paths, texto):
        chamadas.append(texto)
        return {"resultados": respostas.get(texto, [])}
    pesquisar.chamadas = chamadas
    return pesquisar


def test_avisa_so_o_que_e_novo_e_uma_vez_por_dia(tmp_path):
    p = get_paths(tmp_path).ensure()
    assert D.adicionar(p, "ghost of sparta psp", agora=T0).startswith("Na lista")
    assert "já está na lista" in D.adicionar(p, "Ghost of Sparta PSP")
    r = {"ghost of sparta psp": [{"rid": "a", "titulo": "God of War Ghost of Sparta (USA)", "fonte": "prowlarr"}]}
    pq = busca_falsa(r)
    assert D.radar(p, pq, agora=T0) == ['Lista de desejos: achei 1 fonte(s) para "ghost of sparta psp" '
                                       '(ex.: God of War Ghost of Sparta (USA)). Mande "ghost of sparta psp" para ver e baixar.']
    assert D.radar(p, pq, agora=T0 + 3600) == [] and len(pq.chamadas) == 1  # mesmo dia: nem pesquisa
    assert D.radar(p, pq, agora=T0 + 86400) == []  # nada novo
    r["ghost of sparta psp"].append({"rid": "b", "titulo": "God of War Ghost of Sparta (PT-BR)", "fonte": "prowlarr", "ptbr": True})
    assert "versão em PT-BR" in D.radar(p, pq, agora=T0 + 2 * 86400)[0]


def test_ja_na_biblioteca_sai_da_lista(tmp_path):
    p = get_paths(tmp_path).ensure()
    D.adicionar(p, "anguna")
    pq = busca_falsa({"anguna": [{"rid": "x", "titulo": "Anguna", "fonte": "biblioteca"}]})
    assert "já está na sua biblioteca" in D.radar(p, pq)[0] and D.lista(p) == []


def test_no_maximo_dois_por_rodada(tmp_path):
    p = get_paths(tmp_path).ensure()
    for n in ("a1", "b2", "c3"):
        D.adicionar(p, n)
    pq = busca_falsa({})
    D.radar(p, pq, agora=T0)
    assert len(pq.chamadas) == 2
