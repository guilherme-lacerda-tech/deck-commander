import pytest
from dc import handler_deck_gate as m
def test_gate():
    calls=[]
    def ler(p):calls.append(p);return [1]
    def calc(a):calls.append(a);return {'n':1}
    def gate(s,m):calls.append((s,m));return {'estado':'inconclusivo'}
    assert m.avaliar('log',{'deck_fisico':False},ler=ler,calcular=calc,gate=gate)==dict(estatisticas={'n':1},gate={'estado':'inconclusivo'});assert calls==['log',[1],({'n':1},{'deck_fisico':False})]
