"""Saves do RG505 com histórico (melhoria 9): pacote novo só quando algo muda; retenção da Time Machine."""
import importlib.util
from pathlib import Path

from dc import saves_rg505 as S

_spec = importlib.util.spec_from_file_location("ag", Path(__file__).resolve().parents[1] / "tools/pc/rg505_agente.py")
ag = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ag)


def test_so_copia_quando_muda():
    a = "aa  /sdcard/PSP/SAVEDATA/x.bin\nbb  /sd/GBA/fr.sav\n"
    assert ag.saves_mudaram(a, "")
    assert not ag.saves_mudaram("bb  /sd/GBA/fr.sav\naa  /sdcard/PSP/SAVEDATA/x.bin\n", a)  # mesma coisa em outra ordem
    assert ag.saves_mudaram("cc  /sdcard/PSP/SAVEDATA/x.bin\nbb  /sd/GBA/fr.sav\n", a)
    assert not ag.saves_mudaram("", a)  # RG505 não respondeu direito: não grava pacote vazio


def test_receber_guarda_historico(tmp_path, monkeypatch):
    monkeypatch.setenv("DC_BACKUP_DIR", str(tmp_path / "bk"))
    tgz = tmp_path / "saves.tgz"
    tgz.write_bytes(b"x" * 2048)
    t0 = 1_800_000_000.0
    for i in range(7):  # 7 pacotes na mesma hora
        S.receber(tgz, "aa  a\nbb  b\n", agora=t0 + i * 60)
    h = S.historico()
    assert len(h) == 7  # tudo das últimas 48 h fica (até 10)
    assert h[0]["arquivos"] == 2 and h[0]["tamanho"] == 2048
    assert "Cópias dos saves do RG505" in S.texto()
