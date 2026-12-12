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

@pytest.mark.skipif(os.environ.get('DC_SANDBOX_PROBE') != '1', reason='sonda exclusiva do sandbox')
def test_limites_por_processo():
    import resource
    assert resource.getrlimit(resource.RLIMIT_AS)[0] <= 1024**3
    assert resource.getrlimit(resource.RLIMIT_CPU)[0] <= 90
    assert resource.getrlimit(resource.RLIMIT_NPROC)[0] <= 64
    assert resource.getrlimit(resource.RLIMIT_FSIZE)[0] <= 64*1024**2
