import pytest
from dc import fabrica_inspecao as m
import json
def test_ok():
 def fake(a):assert a==['a.iso','--json'];print(json.dumps({'leitor':'ps3_disco','resumo':{'volume':'PS3VOLUME'}}));return 0
 assert m.inspecionar('a.iso',executar=fake)==dict(codigo=0,resultado=dict(leitor='ps3_disco',resumo={'volume':'PS3VOLUME'}))
def test_erro():
 def fake(a):print('{"erro":"não disponível"}');return 3
 assert m.inspecionar('a',executar=fake)['codigo']==3
def test_ruim():
 def fake(a):print('não json');return 0
 with pytest.raises(ValueError):m.inspecionar('a',executar=fake)
