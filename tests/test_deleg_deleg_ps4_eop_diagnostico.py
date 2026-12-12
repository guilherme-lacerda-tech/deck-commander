import pytest
from dc.ps4.eop_diagnostico import analisar


def header(op, body):
    return (3 << 30) | ((body - 1) << 16) | (op << 8)


def test_evento_real_formato_pm4():
    words = [header(0x10, 1), 0, header(0x47, 5), 0x514, 0x12345678,
             (2 << 29) | (2 << 24) | 0x34, 0x11223344, 0x55667788]
    before = words.copy()
    assert analisar(words) == [{'indice': 2, 'evento': 20, 'indice_evento': 5,
                               'endereco': 0x3412345678, 'interrupcao': 2,
                               'selecao_dado': 2, 'dado': 0x5566778811223344}]
    assert words == before


@pytest.mark.parametrize('value', [None, 'x', [True], [-1], [2**32], [0],
                                   [header(0x47, 5), 0], [header(0x47, 1), 0]])
def test_recusa_estruturas_invalidas(value):
    with pytest.raises(ValueError):
        analisar(value)


def test_vazio_e_outros_opcodes():
    assert analisar([]) == []
    assert analisar([header(0x10, 1), 0]) == []
