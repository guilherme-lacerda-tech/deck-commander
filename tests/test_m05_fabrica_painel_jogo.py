import pytest
from dc import fabrica_painel_jogo as m
def test_panel():
 c=[dict(nome='vu',estado='bloqueado',evidencia=None,proximo='capturar')];r=m.relatar('gow1',c,{},'PS2');assert r['contagem']['bloqueado']==1 and not r['publicavel'] and r['componentes']==c
 with pytest.raises(ValueError):m.relatar('gow1',[dict(c[0],estado='aprovado')],{},'PS2')
