import pytest
from dc import vif_mask_mode as m
def test_mask():
 d=[[9,9,9,9]];a=m.aplicar([[5,None,None,None]],d,[1,2,3,4],[7,8,9,10],0xe4,2)
 assert a==dict(destino=[[6,2,7,9]],row=[6,2,3,4]) and d==[[9,9,9,9]]
 with pytest.raises(ValueError):m.aplicar([[None]*4],d,[0]*4,[0]*4,0)
