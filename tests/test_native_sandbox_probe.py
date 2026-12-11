"""Prova executada dentro do sandbox, nunca como teste de produto."""
import os
from pathlib import Path
import socket
import pytest

@pytest.mark.skipif(os.environ.get('DC_SANDBOX_PROBE') != '1', reason='sonda exclusiva do sandbox')
def test_host_e_rede_inacessiveis():
    assert not Path('/mnt/c').exists()
    assert not Path('/home/guilh').exists()
    with pytest.raises(OSError):
        Path('/work/dc/.dc-sandbox-probe').write_text('x')
    with pytest.raises(OSError):
        socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect(('1.1.1.1', 80))
