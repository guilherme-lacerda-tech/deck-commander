import json
import subprocess
import sys

import pytest
from dc.ps4.triagem_log import analisar


def test_eventos_e_prioridade():
    text = 'início\n[Debug] <Critical> SignalFence: Unreachable code!\nShader binary info not found.\nProvided file libc.prx does not exist\n<CRITICAL> outra falha\n'
    assert analisar(text) == {'eventos': [
        {'linha': 2, 'categoria': 'fence_nao_implementado', 'texto': '[Debug] <Critical> SignalFence: Unreachable code!'},
        {'linha': 3, 'categoria': 'metadata_shader_ausente', 'texto': 'Shader binary info not found.'},
        {'linha': 4, 'categoria': 'modulo_ausente', 'texto': 'Provided file libc.prx does not exist'},
        {'linha': 5, 'categoria': 'erro_critico', 'texto': '<CRITICAL> outra falha'}], 'execucao_comprovada': False}


def test_sem_falha_e_entrada_invalida():
    assert analisar('jogo iniciado\n') == {'eventos': [], 'execucao_comprovada': False}
    with pytest.raises(ValueError):
        analisar(None)


def test_cli(tmp_path):
    path = tmp_path / 'log.txt'
    path.write_text('<Critical> SignalFence unreachable', encoding='utf-8')
    result = subprocess.run([sys.executable, '-m', 'dc.ps4.triagem_log', str(path)],
                            capture_output=True, text=True, check=True)
    data = json.loads(result.stdout)
    assert data['eventos'][0]['categoria'] == 'fence_nao_implementado'
    assert data['execucao_comprovada'] is False
