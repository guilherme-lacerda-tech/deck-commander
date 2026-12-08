import pytest
from dc import funcao_comparar as m
import struct
def test_compare():
 a=struct.pack('<I',0x08000001);b=struct.pack('<I',0x08000002)
 assert m.comparar({4:a,8:a},{20:b,16:a,24:bytes(4)})==[dict(destino=16,origens=[4,8],classe='exato'),dict(destino=20,origens=[4,8],classe='candidato'),dict(destino=24,origens=[],classe='novo')]
