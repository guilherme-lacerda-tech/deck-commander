import pytest
from dc import ligar_fabrica_v2 as m
def test_bind():
    calls=[];h='a'*64;p=dict(jogo='gow1',plataforma='ps2')
    def fake(jogo,iso,raiz):calls.append((jogo,iso,raiz));return {'argv':['bash']}
    def evidenciar(k,r):calls.append((k,r));return h
    x=m.ligar(p,{'port_plano':{'iso':'i','raiz':'r'}},evidenciar=evidenciar,verificar=lambda k,s:s==h,apis={'port_plano':fake});assert calls==[];assert x['handlers']['port_plano']()==h;assert calls==[('gow1','i','r'),('port_plano',{'argv':['bash']})]
    x=m.ligar(p,{'texturas_hd':{}},evidenciar=lambda *a:pytest.fail('blocked'),verificar=lambda *a:True,apis={'texturas_hd':lambda p:{'estado':'bloqueado_politica'}})
    with pytest.raises(ValueError):x['handlers']['texturas_hd']()
    with pytest.raises(ValueError):m.ligar(p,{'port_plano':{'iso':'i','raiz':'r','shell':True}},evidenciar=evidenciar,verificar=lambda *a:True)
