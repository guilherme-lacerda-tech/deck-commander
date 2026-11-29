"""Detecção de jogo aberto: ferramenta que só cita o emulador num caminho NÃO é jogo (falha real 28/11/2026)."""
from dc import ops


def test_rclone_dos_saves_nao_e_jogo():
    assert not ops.eh_jogo(["/home/deck/.local/share/deck-commander/bin/rclone", "bisync",
                            "/home/deck/.local/share/duckstation/memcards", "gdrive:DeckCommander/DuckStation/memcards"])
    assert not ops.eh_jogo(["pgrep", "-f", "pcsx2"])


def test_emuladores_e_steam_sao_jogo():
    assert ops.eh_jogo(["/app/bin/duckstation-qt", "-fullscreen", "/r/x.chd"])
    assert ops.eh_jogo(["reaper", "SteamLaunch", "AppId=123", "--", "/bin/dc-launch", "ps2-dmc3"])
    assert ops.eh_jogo(["/usr/bin/flatpak", "run", "net.pcsx2.PCSX2", "-batch"])


def test_le_o_proc(tmp_path):
    (tmp_path / "10").mkdir()
    (tmp_path / "10" / "cmdline").write_bytes(b"rclone\0bisync\0/x/DuckStation\0")
    assert not ops.game_running(str(tmp_path))
    (tmp_path / "11").mkdir()
    (tmp_path / "11" / "cmdline").write_bytes(b"/app/bin/PPSSPPSDL\0/r/gow.iso\0")
    assert ops.game_running(str(tmp_path))


def test_script_com_nome_de_emulador_nao_e_jogo():
    """Falha real 29/11/2026: o próprio script de atualização do PCSX2 virava "jogo aberto" e esperava a si mesmo."""
    assert not ops.eh_jogo(["/usr/bin/bash", "/tmp/atualizar_pcsx2_seguro.sh"])
    assert not ops.eh_jogo(["/usr/bin/python3", "-c", "from dc import ops; print('pcsx2')"])
    assert ops.eh_jogo(["/usr/bin/python3", "/home/deck/.local/bin/dc-launch", "ps2-dmc3"])
    assert ops.eh_jogo(["/home/deck/Applications/DuckStation-x64.AppImage", "-fullscreen", "/r/x.chd"])
