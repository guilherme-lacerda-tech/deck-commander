import pytest
from dc import video_externo as m
def test_video(tmp_path):
 p=tmp_path/'A.mp4';p.write_bytes(b'fixture');mp={'A.PSS':'A.mp4'}
 assert m.selecionar('a.pss',mp,tmp_path,10,11,True)==str(p)
 assert m.selecionar('a.pss',mp,tmp_path,10,12,True) is None
 assert m.selecionar('a.pss',mp,tmp_path,10,10) is None
 assert m.selecionar('a.pss',{'A.PSS':'../A.mp4'},tmp_path,10,10,True) is None
