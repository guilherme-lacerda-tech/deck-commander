"""Conversão automática para o formato do emulador (pedido do dono 29/11/2026): Switch 2 .nup -> dump do Lichii."""
from pathlib import Path

from dc import converter as C
from dc.paths import get_paths


class R:
    def __init__(self, code=0, out="", err=""):
        self.returncode, self.stdout, self.stderr = code, out, err


def _cenario(tmp_path):
    p = get_paths(tmp_path / "dc").ensure()
    raiz = tmp_path / "roms"
    pasta = raiz / "switch2/The Legend of Zelda Ocarina of Time"
    pasta.mkdir(parents=True)
    nup = pasta / "The Legend of Zelda Ocarina of Time [0400486024DEC000][v131072].nup"
    nup.write_bytes(b"x" * 100)
    cli = tmp_path / "cli/squashfs-root/usr/bin/eden-cli"
    cli.parent.mkdir(parents=True)
    cli.write_text("")
    return p, raiz, pasta, nup, cli


def test_converte_confere_e_guarda_o_original(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "FOLGA", 0)
    p, raiz, pasta, nup, cli = _cenario(tmp_path)
    chamadas = []

    def run(cmd, **kw):
        chamadas.append((cmd, kw.get("env", {})))
        destino = Path(cmd[3])
        (destino / "base/exefs").mkdir(parents=True)
        (destino / "base/exefs/main").write_bytes(b"main")
        return R()
    avisos = C.rodar(p, [raiz], jogo_aberto=lambda: False, run=run, cli=cli)
    assert (pasta / "base/exefs/main").is_file() and not nup.exists()
    assert any("convertido para o formato do Lichii" in a for a in avisos)
    assert list(p.quarantine.iterdir())  # original guardado, não apagado
    cmd, env = chamadas[0]
    assert cmd[1] == "--unpack-nup" and "lichii-cli/config" in env["XDG_CONFIG_HOME"].replace("\\", "/")
    assert C.rodar(p, [raiz], jogo_aberto=lambda: False, run=run, cli=cli) == []  # nada pendente


def test_falha_nao_mexe_no_original_e_nao_repete_o_aviso(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "FOLGA", 0)
    p, raiz, pasta, nup, cli = _cenario(tmp_path)
    avisos = C.rodar(p, [raiz], jogo_aberto=lambda: False, run=lambda cmd, **kw: R(1, err="chave ausente"), cli=cli)
    assert nup.exists() and "chave ausente" in avisos[0]
    assert not (pasta.parent / (pasta.name + ".convertendo")).exists()
    assert C.rodar(p, [raiz], jogo_aberto=lambda: False, run=lambda cmd, **kw: R(1), cli=cli) == []


def test_nunca_com_jogo_aberto_nem_sem_espaco(tmp_path, monkeypatch):
    p, raiz, pasta, nup, cli = _cenario(tmp_path)
    assert C.rodar(p, [raiz], jogo_aberto=lambda: True, cli=cli) == []
    monkeypatch.setattr(C, "FOLGA", 10**18)
    avisos = C.rodar(p, [raiz], jogo_aberto=lambda: False, run=lambda *a, **k: R(), cli=cli)
    assert "sem espaço" in avisos[0] and nup.exists()



def test_duas_conversoes_ao_mesmo_tempo_nao_se_atropelam(tmp_path, monkeypatch):
    p, raiz, pasta, nup, cli = _cenario(tmp_path)
    monkeypatch.setattr(C, "_travar", lambda paths: None)  # outra conversão já segura a trava
    assert C.rodar(p, [raiz], jogo_aberto=lambda: False, run=lambda *a, **k: R(1), cli=cli) == []
    assert nup.exists()
