import pytest
from dc import audio_perfil as m
def test_preparar():
 r=m.preparar([100,100],22050,1,44100,-20);assert r['amostras']==[3277]*4 and r['taxa']==44100 and r['antes']['pico']==100 and r['depois']['pico']==3277
def test_silencio():
 assert m.preparar([0,0],22050,2,22050)['amostras']==[0,0]
def test_down():
 with pytest.raises(ValueError):m.preparar([1,2],48000,1,22050)
