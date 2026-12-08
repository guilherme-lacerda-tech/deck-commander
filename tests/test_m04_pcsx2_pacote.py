import pytest
from dc import pcsx2_pacote as m
from dc import texhd
from pathlib import Path
def setup(tmp_path,monkeypatch):
 d,h,o=[tmp_path/x for x in ('d','h','o')];d.mkdir();h.mkdir();n='abc-00000001.png';(d/n).write_bytes(b'a');(h/n).write_bytes(b'b');monkeypatch.setattr(texhd,'_para_pacote',lambda p,q,t:t.write_bytes(q.read_bytes()));return d,h,o,n
def test_pack(tmp_path,monkeypatch):
 d,h,o,n=setup(tmp_path,monkeypatch);assert m.montar(d,h,o,'SLUS-12345')['copiados']==1;assert (o/'SLUS-12345'/'replacements'/n).read_bytes()==b'b';assert m.montar(d,h,o,'SLUS-12345')['iguais']==1;assert (d/n).read_bytes()==b'a'
def test_conflict(tmp_path,monkeypatch):
 d,h,o,n=setup(tmp_path,monkeypatch);m.montar(d,h,o,'X');(h/n).write_bytes(b'c');
 with pytest.raises(ValueError):m.montar(d,h,o,'X')
 assert (o/'X'/'replacements'/n).read_bytes()==b'b'
def test_path(tmp_path,monkeypatch):
 d,h,o,n=setup(tmp_path,monkeypatch)
 with pytest.raises(ValueError):m.montar(d,h,o,'../X')

def test_helper_real(tmp_path):
 pytest.importorskip('numpy'); Image=pytest.importorskip('PIL.Image')
 d,h,o=[tmp_path/x for x in ('d','h','o')]; d.mkdir();h.mkdir();n='abc-00000001.png'
 Image.new('RGBA',(2,2),(255,0,0,255)).save(d/n);Image.new('RGBA',(4,4),(255,0,0,255)).save(h/n)
 old=(d/n).read_bytes(); assert m.montar(d,h,o,'X')['copiados']==1
 with Image.open(o/'X'/'replacements'/n) as im: assert im.size==(4,4) and im.getpixel((0,0))==(255,0,0,255)
 assert (d/n).read_bytes()==old
