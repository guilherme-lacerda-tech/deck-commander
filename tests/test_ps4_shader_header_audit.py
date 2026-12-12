import json
import struct
import subprocess
import sys

import pytest
from dc.ps4.shader_header_audit import localizar


def test_posicao_exata_e_fim_exato():
    data = bytearray(40)
    struct.pack_into('<II', data, 0, 0xBEEB03FF, 2)
    data[8:15] = b'OrbShdr'
    assert localizar(bytes(data)) is None
    data[24:31] = b'OrbShdr'
    assert localizar(bytes(data)) == 24
    assert localizar(struct.pack('<II', 0xBEEB03FF, 0) + b'OrbShdr') == 8


def test_truncamento_e_offset_grande():
    assert localizar(struct.pack('<II', 0xBEEB03FF, 0xffffffff)) is None
    assert localizar(struct.pack('<II', 0xBEEB03FF, 0) + b'OrbShd') is None
    assert localizar(struct.pack('<II', 0, 0) + b'OrbShdr') is None


@pytest.mark.parametrize('value', [b'', b'1234567', None, 'x', bytearray(10)])
def test_recusa_entrada_invalida(value):
    with pytest.raises(ValueError):
        localizar(value)


def test_cli(tmp_path):
    path = tmp_path / 'shader.bin'
    path.write_bytes(struct.pack('<II', 0xBEEB03FF, 0) + b'OrbShdr')
    result = subprocess.run([sys.executable, '-m', 'dc.ps4.shader_header_audit', str(path)],
                            capture_output=True, text=True, check=True)
    assert json.loads(result.stdout) == {'offset': 8, 'header_encontrado': True}
