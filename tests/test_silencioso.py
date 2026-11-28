"""Modo silencioso (2.0 §22): jogo aberto limita downloads e baixa a prioridade dos serviços pesados; ao fechar, volta."""
import subprocess

from dc import silencioso as S
from dc.paths import get_paths


class Q:
    def __init__(self):
        self.lim = 0

    def limite_download(self):
        return self.lim

    def definir_limite_download(self, bps):
        self.lim = bps


def _run(chamadas, unidades="deck-commander-ollama.service loaded active running X\ndeck-commander-bot.service l a r Y\n"):
    def run(cmd, **k):
        chamadas.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, unidades if "list-units" in cmd else "")
    return run


def test_jogo_abre_e_fecha(tmp_path):
    p = get_paths(tmp_path).ensure()
    q, ch = Q(), []
    q.lim = 500_000
    assert "limitados a 3 MB/s" in S.aplicar(p, q, True, run=_run(ch))
    assert q.lim == 3072 * 1024 and S.ativo(p)
    pesos = [c for c in ch if "set-property" in c]
    assert pesos == [["systemctl", "--user", "set-property", "--runtime", "deck-commander-ollama.service",
                      "CPUWeight=10", "IOWeight=10"]]  # o bot NÃO entra: só os pesados
    assert S.aplicar(p, q, True, run=_run(ch)) is None  # continua jogando: nada novo
    assert "de volta ao normal" in S.aplicar(p, q, False, run=_run(ch))
    assert q.lim == 500_000 and not S.ativo(p)
    assert ch[-1][-2:] == ["CPUWeight=100", "IOWeight=100"]


def test_traducao_que_comeca_no_meio_do_jogo_tambem_entra(tmp_path):
    p = get_paths(tmp_path).ensure()
    q, ch = Q(), []
    S.aplicar(p, q, True, run=_run(ch, ""))
    S.aplicar(p, q, True, run=_run(ch, "deck-commander-traducao-ab12.service loaded active running T\n"))
    assert ch[-1][4] == "deck-commander-traducao-ab12.service" and ch[-1][-1] == "IOWeight=10"


def test_desligado_nao_mexe(tmp_path):
    p = get_paths(tmp_path).ensure()
    S.definir(p, ligado=False)
    q, ch = Q(), []
    assert S.aplicar(p, q, True, run=_run(ch)) is None and q.lim == 0 and not ch
