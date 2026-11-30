from __future__ import annotations

import struct
import wave

import pytest

from dc.native import audio_gow


def _quadro(nibble: int, *, flag: int = 0) -> bytes:
    return bytes([0x0C, flag]) + bytes([nibble | (nibble << 4)]) * 14


def _vag(corpo: bytes) -> bytes:
    cabecalho = bytearray(48)
    cabecalho[:4] = b"VAGp"
    struct.pack_into(">II", cabecalho, 0x0C, len(corpo), 22050)
    return bytes(cabecalho) + corpo


def _vpk(canal_esquerdo: bytes, canal_direito: bytes) -> bytes:
    cabecalho = bytearray(0x800)
    cabecalho[:4] = b"VPK "
    struct.pack_into("<IIIII", cabecalho, 0x04, len(canal_esquerdo), 0x800, 32, 48000, 2)
    return bytes(cabecalho) + canal_esquerdo + canal_direito


def test_decodifica_vag_sintetico_e_grava_wav_sem_tocar_origem(tmp_path):
    origem = tmp_path / "fala.VAG"
    origem.write_bytes(_vag(_quadro(1) + _quadro(0, flag=7)))
    antes = origem.read_bytes()

    audio = audio_gow.decodificar_arquivo(origem)
    destino = audio_gow.gravar_wav(audio, tmp_path / "saida.wav")

    assert audio["taxa"] == 22050 and audio["canais"] == 1
    assert audio["amostras"] == (1,) * 28 and origem.read_bytes() == antes
    with wave.open(str(destino), "rb") as arquivo:
        assert (arquivo.getnchannels(), arquivo.getframerate(), arquivo.getnframes()) == (1, 22050, 28)


def test_decodifica_vpk_sintetico_intercalado():
    audio = audio_gow.decodificar_vpk(_vpk(_quadro(1), _quadro(2)))
    assert audio["taxa"] == 48000 and audio["canais"] == 2
    assert audio["amostras"][:6] == (1, 2, 1, 2, 1, 2)


def test_recusa_cabecalhos_e_blocos_invalidos():
    with pytest.raises(ValueError, match="VAGp"):
        audio_gow.decodificar_vag(b"invalido")
    with pytest.raises(ValueError, match="PS-ADPCM"):
        audio_gow.decodificar_ps_adpcm(b"x")


def test_catalogo_audio_so_afirma_o_que_nome_ou_tamanho_sustenta():
    resumo = audio_gow.catalogar([
        {"nome": "BATALHA.VPK", "tamanho": 1000},
        {"nome": "P00MI01.VAG", "tamanho": 2000},
        {"nome": "HIT.VAG", "tamanho": 100},
        {"nome": "AMBIGUO.VAG", "tamanho": 20000},
    ])
    assert resumo["música"]["quantidade"] == 1
    assert resumo["fala"]["quantidade"] == 1
    assert resumo["efeito provável (tamanho)"]["quantidade"] == 1
    assert resumo["não classificado"]["quantidade"] == 1
