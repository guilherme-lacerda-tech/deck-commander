import pytest
from dc import pss_demux as m
def test_extract(tmp_path):
 p=tmp_path/'a.pss';pack=bytes([0,0,1,0xba,0x44])+bytes(9)
 def pes(i,b):return bytes([0,0,1,i])+int(len(b)+3).to_bytes(2,'big')+bytes([0x80,0,0])+b
 p.write_bytes(pack+pes(0xe0,b'abc')+pes(0xbd,b'ADPCM')+pes(0xe0,b'd'))
 d=tmp_path/'out';assert m.extrair(p,d)=={'e0':4,'bd':5} and (d/'e0.bin').read_bytes()==b'abcd' and (d/'bd.bin').read_bytes()==b'ADPCM'
 with pytest.raises(FileExistsError):m.extrair(p,d)
