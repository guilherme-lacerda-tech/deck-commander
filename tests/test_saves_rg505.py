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
    import io, tarfile
    tgz = tmp_path / "saves.tgz"
    with tarfile.open(tgz, "w:gz") as tt:
        info = tarfile.TarInfo("sdcard/PSP/SAVEDATA/X/DATA.BIN"); info.size = 2048
        tt.addfile(info, io.BytesIO(b"x" * 2048))
    t0 = 1_800_000_000.0
    for i in range(7):  # 7 pacotes na mesma hora
        S.receber(tgz, "aa  a\nbb  b\n", agora=t0 + i * 60)
    h = S.historico()
    assert len(h) == 7  # tudo das últimas 48 h fica (até 10)
    assert h[0]["arquivos"] == 2 and h[0]["tamanho"] == tgz.stat().st_size
    assert "Cópias dos saves do RG505" in S.texto()


def test_pacote_corrompido_e_recusado(tmp_path, monkeypatch):
    """Falha real 29/11/2026: o pacote chegava corrompido e era guardado como se fosse cópia."""
    import pytest
    monkeypatch.setenv("DC_BACKUP_DIR", str(tmp_path / "bk"))
    ruim = tmp_path / "ruim.tgz"
    ruim.write_bytes(bytes([0x1F, 0x8B]) + b"lixo" * 100)  # começa como gzip, mas é lixo
    with pytest.raises(ValueError):
        S.receber(ruim, "aa  a")
    assert S.historico() == []
    with pytest.raises(RuntimeError):
        ag.conferir_pacote(ruim, 1)
