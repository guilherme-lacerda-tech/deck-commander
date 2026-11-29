"""Bot do RG505 no repositório: segredos cifrados (OE-22-8) e sync sem pasta com nome de ROM."""
import importlib.util
import json
import sys
from pathlib import Path

PASTA = Path(__file__).resolve().parents[1] / "tools/pc/rg505"
sys.path.insert(0, str(PASTA))


def _mod(nome):
    spec = importlib.util.spec_from_file_location(nome, PASTA / f"{nome}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_segredos_nunca_vao_em_texto_para_o_disco():
    S = _mod("segredos")
    cfg = {"telegram_token": "123:ABC", "qbit": {"password": "senha-secreta", "url": "x"}, "offset": 5}
    disco = S.para_disco(cfg)
    texto = json.dumps(disco)
    assert "123:ABC" not in texto and "senha-secreta" not in texto and disco["offset"] == 5
    assert S.para_disco(disco) == disco  # já cifrado: não cifra de novo
    assert S.para_uso(disco) == cfg


def test_pasta_com_nome_de_rom_e_achatada():
    sync = _mod("rg505_sync")
    assert sync.caminho_remoto("/sd/ROMS", "PSP", "God of War.ISO/God of War.iso") == "/sd/ROMS/PSP/God of War.iso"
    assert sync.caminho_remoto("/sd/ROMS", "PSX", "FF Tactics (BR)/fft.cue") == "/sd/ROMS/PSX/FF Tactics (BR)/fft.cue"
