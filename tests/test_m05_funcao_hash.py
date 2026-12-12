import pytest
from dc import funcao_hash as m
import struct,hashlib
def test_hash():
 a=struct.pack('<II',0x08000001,0x24020001);b=struct.pack('<II',0x08001234,0x24020001)
 assert m.hash_bloco(a)==m.hash_bloco(b)==hashlib.sha256(struct.pack('<II',0x08000000,0x24020001)).hexdigest()
 assert m.exato(a)!=m.exato(b) and m.hash_bloco(a)!=m.hash_bloco(struct.pack('<II',0x0c000001,0x24020001))
 with pytest.raises(ValueError):m.hash_bloco(b'a')
