import pytest
from dc import r5900_cobertura as m
import struct
from dc import r5900_segmentos
def test_contagem(monkeypatch):
 monkeypatch.setattr(r5900_segmentos,'segmentos',lambda p:[dict(base=0,dados=struct.pack('<4I',0,0x24010001,0x08000000,0x48000000))]);r=m.cobertura('x');assert r['total']==4 and r['traduziveis']==2 and r['percentual']==50 and r['nao_cobertos']=={'J':1,'UNKNOWN':1}
def test_vazio(monkeypatch):
 monkeypatch.setattr(r5900_segmentos,'segmentos',lambda p:[]);assert m.cobertura('x')['percentual']==0
def test_repeticao(monkeypatch):
 monkeypatch.setattr(r5900_segmentos,'segmentos',lambda p:[dict(base=0,dados=b'\0'*12)]);assert m.cobertura('x')['histograma']=={'NOP':3}
