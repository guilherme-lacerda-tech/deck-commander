import pytest
from dc import reuso_port as m
def test_reuso():
 ms=[dict(destino=1,origens=[3],classe='exato'),dict(destino=2,origens=[3,4],classe='exato'),dict(destino=3,origens=[4],classe='candidato'),dict(destino=4,origens=[],classe='novo')]
 assert m.planejar(ms,{'gs':'a','texturas':None},{'gs':'a','texturas':None})==dict(funcoes_exatas=[1],candidatos=[2,3],gs_candidato=True,texturas_candidatas=False)
