import pytest
from dc import ee_syscalls as m
def test_hle():
 log=[];assert m.despachar(0x20,[5],{0x20:lambda x:x+1},log)==6 and not log
 with pytest.raises(NotImplementedError):m.despachar(0x44,[2],{},log)
 assert log==[{'numero':0x44,'args':[2],'estado':'nao_implementado'}] and m.catalogo()[0x70]=='GsGetIMR'
