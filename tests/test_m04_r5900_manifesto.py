import pytest
from dc import r5900_manifesto as m
import struct
from dc import r5900_segmentos
def test_plano(monkeypatch):
 monkeypatch.setattr(r5900_segmentos,'segmentos',lambda p:[dict(base=0,dados=b'\0'*8)]);r=m.plano('x');assert r['estado']=='analise_estatica' and r['funcoes_candidatas']==1 and r['blocos_candidatos']==1 and r['cobertura']['total']==2
def test_parcial(monkeypatch):
 monkeypatch.setattr(r5900_segmentos,'segmentos',lambda p:[dict(base=0,dados=struct.pack('<I',0x08000000))]);assert m.plano('x')['estado']=='analise_parcial'
def test_vazio(monkeypatch):
 monkeypatch.setattr(r5900_segmentos,'segmentos',lambda p:[]);assert m.plano('x')['blocos_candidatos']==0
