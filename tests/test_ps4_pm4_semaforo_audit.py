import json
import subprocess
import sys

import pytest
from dc.ps4.pm4_semaforo_audit import inspecionar


def header(op, count):
    return (3 << 30) | ((count - 1) << 16) | (op << 8)


def test_decodifica_pacotes_e_preserva_entrada():
    words = [header(0x10, 1), 0, header(0x39, 2), 0x345678bf, 0xc0100012,
             header(0x39, 2), 0x80, 0x34]
    before = words.copy()
    assert inspecionar(words) == [
        {'indice': 2, 'endereco': 0x12345678b8, 'sinaliza': True, 'escreve_um': True},
        {'indice': 5, 'endereco': 0x3400000080, 'sinaliza': False, 'escreve_um': False}]
    assert words == before


@pytest.mark.parametrize('words', [[0], [header(0x39, 2), 1], [header(0x39, 1), 1],
                                     [header(0x10, 2), 1], [-1], [2**32], [True], 'x', None])
def test_erro_de_formato(words):
    with pytest.raises(ValueError):
        inspecionar(words)


def test_vazio_e_pacote_ignorado():
    assert inspecionar([]) == []
    assert inspecionar([header(0x10, 1), 0]) == []


def test_cli(tmp_path):
    path = tmp_path / 'pm4.json'
    path.write_text(json.dumps([header(0x39, 2), 0x80, 0x34]), encoding='utf-8')
    result = subprocess.run([sys.executable, '-m', 'dc.ps4.pm4_semaforo_audit', str(path)],
                            capture_output=True, text=True, check=True)
    assert json.loads(result.stdout) == [{'indice': 0, 'endereco': 0x3400000080,
                                           'sinaliza': False, 'escreve_um': False}]
