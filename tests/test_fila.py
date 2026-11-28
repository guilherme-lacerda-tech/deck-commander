"""Fila de downloads com prioridade (2.0 §21, melhoria 8)."""
from dc import bot, fila, universal
from dc.paths import get_paths

TS = [{"hash": "a", "name": "Okami (USA).iso", "progress": 0.2, "priority": 2, "state": "queuedDL", "eta": 8640000},
      {"hash": "b", "name": "God of War II (BR).iso", "progress": 0.5, "priority": 1, "state": "downloading", "eta": 600},
      {"hash": "c", "name": "Anguna.gba", "progress": 1, "priority": 0, "state": "stalledUP"}]


def test_texto_em_ordem_da_fila():
    t = fila.texto(TS)
    assert t.index("God of War") < t.index("Okami") and "1 concluído" in t and "~10 min" in t
    assert fila.texto([]) == "Fila vazia."


class Q:
    def __init__(self):
        self.feito = []

    def torrents(self):
        return TS

    def __getattr__(self, n):
        return lambda *a, **k: self.feito.append((n, a, k))


def _bot(tmp_path):
    x = bot.Bot(get_paths(tmp_path).ensure(), "T")
    x.cfg["allowed"] = [1]
    x.call = lambda *a, **k: []
    x.qbt = Q()
    return x


def test_prioriza_vai_para_o_topo(tmp_path):
    x = _bot(tmp_path)
    assert x.handle(1, 9, "/prioriza okami").startswith("Primeiro da fila agora: Okami")
    assert ("prioridade", (["a"], "topo"), {}) in x.qbt.feito


def test_cancelar_nao_apaga_arquivos(tmp_path):
    x = _bot(tmp_path)
    x.handle(1, 9, "/cancelar okami")
    assert ("delete", ("a",), {"delete_files": False}) in x.qbt.feito


def test_frases():
    assert universal.intencao("o que está baixando?") == "/fila"
    assert universal.intencao("prioriza esse god of war") == "/prioriza god of war"
    assert universal.intencao("pausa as traduções") is None  # não é download: fica para o modo silencioso
    assert universal.intencao("pausa o okami") == "/pausar okami"
