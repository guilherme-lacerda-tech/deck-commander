import pytest
from dc import deck_gate_cena as m
def test_gate():
 s=dict(n=240,media=60,low1=55,p99_ms=18.2);d=dict(deck_fisico=True,cena='navio',build_sha256='a'*64,duracao_s=60)
 assert m.avaliar(s,d)==dict(estado='aprovado_cena',faltam=[])
 assert m.avaliar(dict(s,low1=54),d)==dict(estado='reprovado',faltam=['low1'])
 assert m.avaliar(s,dict(d,deck_fisico=False))['estado']=='inconclusivo'
