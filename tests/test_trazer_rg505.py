"""Trazer jogos do RG505 para o Deck (pedido do dono, 29/11/2026)."""
import hashlib
import importlib.util
import json
import time
from pathlib import Path

import pytest

from dc import trazer_rg505 as T
from dc import universal as U
from dc.paths import get_paths

_spec = importlib.util.spec_from_file_location("ag", Path(__file__).resolve().parents[1] / "tools/pc/rg505_agente.py")
ag = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ag)


@pytest.fixture
def paths(tmp_path, monkeypatch):
    monkeypatch.setattr(T, "RESERVA", 0)  # a pasta temporária do Deck é pequena: o teste não depende do disco
    p = get_paths(tmp_path / "dc").ensure()
    U.gravar_batimento(p, {"id": "deck", "visto": time.time(), "jogos": [
        {"titulo": "Okami", "console": "ps2", "caminho": "/r/okami.iso", "game_id": "ps2-okami"}]})
    U.gravar_batimento(p, {"id": "rg505", "visto": time.time(), "jogos": [
        {"titulo": "Okami", "console": "ps2", "caminho": "/sd/PS2/okami.iso"},
        {"titulo": "Suikoden (USA) (Rev 1)", "console": "psx", "caminho": "/sd/PSX/Suikoden (USA) (Rev 1).cue"},
        {"titulo": "Sonic The Hedgehog", "console": "mastersystem", "caminho": "/sd/MS/Sonic.sms"},
        {"titulo": "Luigi's Mansion (USA)", "console": "gc", "caminho": "/sd/CUBE/Luigi's Mansion (USA).7z"},
        {"titulo": "Jogo Estranho", "console": "xyz", "caminho": "/sd/X/a.bin"}]})
    return p


def _chegar(paths, jid, arquivos: dict[str, bytes]):
    area = paths.data / "receber-rg505" / jid
    area.mkdir(parents=True)
    linhas = []
    for n, b in arquivos.items():
        (area / n).write_bytes(b)
        linhas.append(f"{hashlib.sha256(b).hexdigest()}  {n}")
    (area / "SHA256SUMS").write_text("\n".join(linhas) + "\n", "utf-8")
    return area


def test_lista_so_o_que_nao_esta_no_deck(paths):
    titulos = {x["titulo"] for x in T.so_no_rg505(paths)}
    assert "Okami" not in titulos and "Suikoden (USA) (Rev 1)" in titulos
    assert not next(x for x in T.so_no_rg505(paths) if x["titulo"] == "Jogo Estranho")["abre"]
    assert "4 jogos estão só no RG505" in T.texto(paths)


def test_pedir_poe_na_fila_com_console_do_deck(paths):
    msg, _ = T.pedir(paths, "sonic")
    assert "Na fila" in msg
    job = T.pendentes(paths)[0]
    assert job["console"] == "sms" and job["origem"] == "/sd/MS/Sonic.sms"  # Master System = pasta sms no Deck
    assert "já está na fila" in T.pedir(paths, "sonic")[0]
    assert "já está no Deck" in T.pedir(paths, "okami")[0]
    assert "não abre" in T.pedir(paths, "jogo estranho")[0]


def test_receber_jogo_de_cd_vai_para_pasta_e_entra_como_do_deck_commander(paths, tmp_path):
    T.pedir(paths, "suikoden")
    jid = T.pendentes(paths)[0]["id"]
    _chegar(paths, jid, {"Suikoden (USA) (Rev 1).cue": b'FILE "Suikoden (USA) (Rev 1).bin" BINARY\n',
                         "Suikoden (USA) (Rev 1).bin": b"x" * 4096})
    roms = tmp_path / "roms"
    msg = T.receber(paths, jid, roms=roms, biblioteca=False)
    assert "veio do RG505 (2 arquivo(s)" in msg
    cue = roms / "psx/Suikoden (USA) (Rev 1)/Suikoden (USA) (Rev 1).cue"
    assert cue.is_file()
    st = json.loads((paths.state / "sync-state.json").read_text("utf-8"))
    from dc.biblioteca import do_deck_commander, origem_dc
    assert do_deck_commander(str(cue), origem_dc(paths))  # entra na biblioteca mesmo com EmuDeck
    assert st["ingested"][f"rg505-{jid}"]["origem"] == "rg505"
    assert T.avisos(paths) == ["🎮 Suikoden (USA) (Rev 1) chegou do RG505 e já está na biblioteca do Deck."]
    assert T.avisos(paths) == []


def test_arquivo_diferente_nao_entra(paths, tmp_path):
    T.pedir(paths, "sonic")
    jid = T.pendentes(paths)[0]["id"]
    area = _chegar(paths, jid, {"Sonic.sms": b"certo"})
    (area / "Sonic.sms").write_bytes(b"errado")
    with pytest.raises(ValueError, match="sha256"):
        T.receber(paths, jid, roms=tmp_path / "roms", biblioteca=False)
    assert not (tmp_path / "roms/sms/Sonic.sms").exists()


def test_nome_com_barra_no_sha256sums_e_recusado(paths, tmp_path):
    T.pedir(paths, "sonic")
    jid = T.pendentes(paths)[0]["id"]
    area = _chegar(paths, jid, {"Sonic.sms": b"a"})
    (area / "SHA256SUMS").write_text(f"{hashlib.sha256(b'a').hexdigest()}  ../../x\n", "utf-8")
    with pytest.raises(ValueError, match="estranho"):
        T.receber(paths, jid, roms=tmp_path / "roms", biblioteca=False)


def test_gamecube_em_7z_e_extraido(paths, tmp_path):
    T.pedir(paths, "luigi")
    jid = T.pendentes(paths)[0]["id"]
    _chegar(paths, jid, {"Luigi's Mansion (USA).7z": b"7z"})

    def run(cmd, **kw):
        assert cmd[:3] == ["7z", "x", "-y"]
        destino = Path(cmd[3][2:])
        (destino / "Luigi's Mansion (USA).iso").write_bytes(b"iso")
        return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()
    T.receber(paths, jid, roms=tmp_path / "roms", biblioteca=False, run=run)
    assert (tmp_path / "roms/gc/Luigi's Mansion (USA)/Luigi's Mansion (USA).iso").is_file()
    assert not list((tmp_path / "roms/gc").rglob("*.7z"))


def test_copiando_parado_ha_muito_tempo_volta_para_a_fila(paths):
    T.pedir(paths, "sonic")
    jid = T.pendentes(paths)[0]["id"]
    T._marcar(paths, jid, estado="copiando", inicio=time.time())
    assert T.pendentes(paths) == []
    T._marcar(paths, jid, inicio=time.time() - 7 * 3600)
    assert len(T.pendentes(paths)) == 1


def test_agente_pega_todas_as_faixas_do_cd():
    textos = {"/sd/PSX/J.cue": 'FILE "J (Track 1).bin" BINARY\n  TRACK 01 MODE2/2352\nFILE "J (Track 2).bin" BINARY\n',
              "/sd/PSX/J.m3u": "J.cue\n", "/sd/PSX/Mal.cue": 'FILE "../../etc/x" BINARY\n'}
    assert ag.arquivos_do_jogo("/sd/PSX/J.cue", textos.get) == ["/sd/PSX/J.cue", "/sd/PSX/J (Track 1).bin", "/sd/PSX/J (Track 2).bin"]
    assert ag.arquivos_do_jogo("/sd/PSX/J.m3u", textos.get)[0] == "/sd/PSX/J.m3u"
    assert len(ag.arquivos_do_jogo("/sd/PSX/J.m3u", textos.get)) == 4
    assert ag.arquivos_do_jogo("/sd/PSX/Mal.cue", textos.get) == ["/sd/PSX/Mal.cue"]  # nada fora da pasta
    assert ag.arquivos_do_jogo("/sd/GBA/a.gba", textos.get) == ["/sd/GBA/a.gba"]


def test_snes_na_pasta_nes_e_faixa_no_titulo():
    """Falha real 29/11/2026: Super Metroid (.sfc na pasta NES do RG505) aparecia como NES."""
    j = ag.jogos_de("/sd/NES/Super Metroid.sfc\n/sd/NES/Kirby.nes\n/sd/PSX/Dino (Track 1).bin\n/sd/ST/GH.cue\n", "/sd")
    assert [(x["titulo"], x["console"]) for x in j] == [("Super Metroid", "snes"), ("Kirby", "nes"),
                                                        ("Dino", "psx"), ("GH", "saturn")]


def test_frases_viram_comando():
    assert U.intencao("traz o suikoden do rg505 pro deck") == "/trazer_rg505 suikoden"
    assert U.intencao("jogos do rg505 que não está no deck") == "/trazer_rg505"


def test_sem_espaco_nao_entra(paths, tmp_path, monkeypatch):
    monkeypatch.setattr(T, "RESERVA", 10**18)
    T.pedir(paths, "sonic")
    jid = T.pendentes(paths)[0]["id"]
    _chegar(paths, jid, {"Sonic.sms": b"a"})
    with pytest.raises(ValueError, match="pouco espaço"):
        T.receber(paths, jid, roms=tmp_path / "roms", biblioteca=False)


def test_saturn_tem_nome():
    assert U.CONSOLES["saturn"] == "Saturn"
