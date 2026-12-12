import pytest
from dc import psarc_bloco_v2 as m
import zlib
def test_bloco():
    assert m.decodificar(b'abc',3,'lzma')==b'abc'; c=zlib.compress(b'x'*256);assert m.decodificar(c,256,'zlib')==b'x'*256
    for b,n,cod in [(c[:-1],256,'zlib'),(c+b'x',256,'zlib'),(c,32,'zlib'),(c,256,'lzma')]:
        with pytest.raises(ValueError):m.decodificar(b,n,cod)
