import pytest
from dc import ps3_prx_inventario as m
def test_prx(tmp_path):
 (tmp_path/'x.sprx').write_bytes(b'SCE'+bytes(1)+b'body');(tmp_path/'a.prx').write_bytes(bytes([127])+b'ELF');(tmp_path/'skip.txt').write_bytes(b'1234')
 assert m.inventariar(tmp_path)==[dict(caminho='a.prx',tamanho=4,tipo='ELF'),dict(caminho='x.sprx',tamanho=8,tipo='SCE')]
