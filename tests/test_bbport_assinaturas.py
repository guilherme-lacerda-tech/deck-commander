import pytest

from dc.ps4.bbport_assinaturas import localizar


def test_apenas_segmentos_executaveis_e_candidatos_sobrepostos():
    elf = b'xxABABAxxxxABABA'
    headers = [
        {'type': 1, 'flags': 5, 'offset': 2, 'filesz': 5, 'vaddr': 0x1000},
        {'type': 1, 'flags': 6, 'offset': 11, 'filesz': 5, 'vaddr': 0x2000},
    ]
    assert localizar(elf, headers, b'ABA') == [0x1000, 0x1002]
    assert localizar(elf, headers, b'BAxx') == []  # não atravessa fim do segmento


def test_recusa_assinatura_vazia_e_segmento_truncado():
    with pytest.raises(ValueError):
        localizar(b'x', [], b'')
    with pytest.raises(ValueError):
        localizar(b'x', [{'type': 1, 'flags': 1, 'offset': 0, 'filesz': 2, 'vaddr': 0}], b'x')
