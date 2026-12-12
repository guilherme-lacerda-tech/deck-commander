import pytest
from dc import registro_handlers_v2 as m
def test_registry():
    calls=[];h='a'*64;r=m.registrar({'port_plano':lambda:calls.append(1) or h},lambda k,v:k=='port_plano' and v==h);assert not calls;assert r['handlers']['port_plano']()==h;assert calls==[1];assert 'gate_deck' in r['niveis']['Native']
    with pytest.raises(ValueError):m.registrar({'fake':lambda:h},lambda k,v:True)
    r=m.registrar({'gate_deck':lambda:h},lambda k,v:False)
    with pytest.raises(ValueError):r['handlers']['gate_deck']()
