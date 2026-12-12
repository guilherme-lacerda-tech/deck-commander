import pytest
from dc import iop_inventario as m
import hashlib
def test_irx(tmp_path):
 p=tmp_path/'CDVD.IRX';p.write_bytes(b'ELFabc');(tmp_path/'no.txt').write_text('x')
 a=m.inventariar(tmp_path,{'cdvd.irx':'hle_candidato'})
 assert a==[dict(caminho='CDVD.IRX',tamanho=7,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),elf=True,estrategia='hle_candidato')]
 assert m.inventariar(tmp_path,{})[0]['estrategia']=='pendente'
