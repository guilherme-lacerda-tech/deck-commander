"""Conta de espaço antes de baixar (2.0 §15 / melhoria 7)."""
from dc import armazenamento as A

GB = A.GB


def test_compactado_conta_a_extracao():
    assert A.necessario(10 * GB, "Jogo (USA).7z") == 21 * GB
    assert A.necessario(10 * GB, "Jogo (USA).iso") == 11 * GB
    assert A.necessario(None, "x") is None


def test_recusa_quando_nao_cabe_e_conta_reserva():
    ok, msg = A.checar(10 * GB, "Jogo.iso", livre=20 * GB, reserva=6 * GB, total=500 * GB)
    assert not ok and "~11.0 GB" in msg and "6.0 GB já reservados" in msg  # 20 - 6 - 25 (5% de 500) < 11


def test_cabe_sem_dizer_nada():
    assert A.checar(4 * GB, "Jogo.iso", livre=200 * GB, total=500 * GB) == (True, "")


def test_tamanho_desconhecido_so_avisa_se_estiver_apertado():
    assert A.checar(None, "x", livre=300 * GB)[1] == ""
    ok, msg = A.checar(None, "x", livre=12 * GB)
    assert ok and "Tamanho desconhecido" in msg


def test_reserva_ignora_concluidos():
    assert A.reservado([{"amount_left": 5 * GB, "progress": 0.5}, {"amount_left": 0, "progress": 1}]) == 5 * GB


def test_bot_recusa_download_sem_espaco(tmp_path, monkeypatch):
    from dc import bot, dispositivos
    from dc.paths import get_paths
    x = bot.Bot(get_paths(tmp_path).ensure(), "T")
    monkeypatch.setattr(A, "livre_em", lambda p: (8 * GB, 500 * GB))
    monkeypatch.setattr(x, "qbt", type("Q", (), {"torrents": lambda self: []})())
    monkeypatch.setattr(dispositivos, "compatibilidade", lambda d, c: ("sim", ""))
    chamado = []
    monkeypatch.setattr(x, "_adicionar_torrent_prowlarr", lambda *a: chamado.append(a) or "ok")
    r = {"rid": "1", "titulo": "Jogo Grande.iso", "console": "ps2", "tamanho": 6 * GB,
         "acao": {"tipo": "prowlarr", "download_url": "http://x"}}
    msg = x._baixar_resultado(1, 9, r, "deck")
    assert msg.startswith("Sem espaço") and not chamado
