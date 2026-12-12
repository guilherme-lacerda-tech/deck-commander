import struct

import pytest

from dc.ps4.bbport_fluxo import verificar_evento, verificar_lod


def segmentos(n):
    return [{'type': 1, 'flags': 5, 'vaddr': 0x1000, 'offset': 0, 'filesz': n}]


def test_evento_valida_alvo_e_limite():
    elf = bytearray(80)
    elf[8:16] = b'\x45\x31\xe4\xe9' + struct.pack('<i', 5)
    r = verificar_evento(elf, segmentos(len(elf)), 0x1020)
    assert r['candidato_desconhecido'] == '0x1008'
    assert r['destino_desconhecido'] == '0x1015'
    elf[8:11] = b'\x90' * 3
    assert not verificar_evento(elf, segmentos(len(elf)), 0x1020)['formato_esperado']
    assert not verificar_evento(elf, segmentos(9), 0x1020)['destino_no_codigo']


def test_lod_decodifica_ramo_e_recusa_destino_fora():
    assinatura = b'\x90\x0f\x84' + struct.pack('<i', 20) + b'\x90'
    elf = bytearray(64)
    elf[16:24] = assinatura
    elf[43:46] = b'\x49\x8b\x00'
    r = verificar_lod(elf, segmentos(len(elf)), 0x1010, assinatura)
    assert r['candidato_todos_cheios'] == '0x102b'
    assert r['candidato_continuacao'] == '0x1018'
    assert r['epilogo_esperado']
    assert not verificar_lod(elf, segmentos(30), 0x1010, assinatura)['destinos_no_codigo']
    with pytest.raises(ValueError):
        verificar_lod(elf, segmentos(len(elf)), 0x1010, b'\x90')
