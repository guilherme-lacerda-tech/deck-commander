import pytest
from dc import pcsx2_nome as m
def test_direto():
 assert m.nome(0xabc,0x653)=='abc-00000653.png';assert m.ler('abc-00000653.png')['clut'] is None
def test_paleta():
 s='abc-1-r32x64-00006653-mip2.dds';r=m.ler(s);assert r==dict(tex=0xabc,bits=0x6653,clut=1,mip=2,regiao=(32,64),ext='dds');assert m.nome(**r)==s
def test_invalido():
 for s in ('../abc-00000653.png','a-00000653-mip0.png','a-00000653.exe'):
  with pytest.raises(ValueError):m.ler(s)
