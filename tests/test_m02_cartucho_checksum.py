import struct as s
import json, zlib, hashlib
import pytest
from dc import cartucho_checksum as m
def test_snes(tmp_path):
    b=bytearray(32768);o=0x7fc0;b[o:o+21]=b'GAME'.ljust(21);b[o+21]=0x20;c=(sum(b)+510)&65535;s.pack_into('<HH',b,o+28,c^65535,c);p=tmp_path/'s';p.write_bytes(b);assert m.resumir(p,'snes')==dict(titulo='GAME',checksum=c,calculado=c,valido=True);b[3]=1;p.write_bytes(b);assert not m.resumir(p,'snes')['valido']
def test_md(tmp_path):
    b=bytearray(516);b[0x100:0x104]=b'SEGA';b[0x150:0x180]=b'WORLD'.ljust(48);b[512:]=b'\x12\x34\x00\x02';s.pack_into('>H',b,0x18e,0x1236);p=tmp_path/'m';p.write_bytes(b);assert m.resumir(p,'megadrive')['valido'];assert m.resumir(p,'megadrive')['titulo']=='WORLD';p.write_bytes(b[:-1]);
    with pytest.raises(ValueError):m.resumir(p,'megadrive')
