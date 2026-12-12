import pytest
from dc import fabrica_etapas as m
def test_plan():
 e=[dict(id='a',depende=[],fingerprint='x'),dict(id='b',depende=['a'],fingerprint='y')];c={'a':dict(fingerprint='x',verificado=True),'b':dict(fingerprint='y',verificado=True)}
 assert m.planejar(e,'b',c)==[dict(id='a',estado='reutilizar'),dict(id='b',estado='reutilizar')]
 assert m.planejar(e,'b',dict(c,a=dict(fingerprint='z',verificado=True)))[1]['estado']=='executar'
 with pytest.raises(ValueError):m.planejar(e[::-1],'a',c)
