import pytest
from dc import pcm_nivel as m
def test_rms():
 r=m.medir([-16384,16384]);assert r['rms']==16384 and r['dbfs_rms']==pytest.approx(-6.0206,abs=.0001)
def test_limitador():
 assert m.normalizar([100,-100],0,1000)==[1000,-1000];assert m.normalizar([0,0])==[0,0];assert m.medir([0])['dbfs_rms'] is None
def test_invalido():
 with pytest.raises(ValueError):m.medir([32768])
