import pytest
from dc import vif_posicoes as m
import struct
def bloco():return struct.pack('<I12h',0x6d030000,1,2,3,99,-1,0,1,99,4,5,6,99)
def test_xyz():
 r=m.posicoes(bloco(),.5,[(0,1,2)]);assert r==dict(vertices=[(.5,1,1.5),(-.5,0,.5),(2,2.5,3)],faces=[(0,1,2)])
def test_pointcloud():assert m.posicoes(bloco(),1,[])['faces']==[]
def test_bad():
 with pytest.raises(ValueError):m.posicoes(bloco()[:-1],1,[])
 with pytest.raises(ValueError):m.posicoes(bloco(),1,[(0,1,3)])
