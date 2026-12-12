import pytest
from dc import motor_ps2_frametimes as m

def gerar(p,n=4000,dt=16.6):
    ns=int(dt*1000000)
    p.write_text(','.join(m.CAMPOS)+'\n'+'\n'.join(f'{i},{dt},{(i-1)*ns},{1700000000000+(i-1)*ns//1000000},{i//10},0,0,0' for i in range(2,n+2))+'\n')

def test_gate(tmp_path):
    p=tmp_path/'f.csv';gerar(p);a=m.ler(p,aquecimento=100);r=m.resumir(a,dict(deck_fisico=True,cena='navio',build_sha256='a'*64));assert len(a)==3901;assert r['gate']['estado']=='aprovado_cena';assert r['certificado'] is False;assert abs(r['estatisticas']['media']-1000/16.6)<1e-9
    assert m.resumir(a,dict(deck_fisico=False,cena='navio',build_sha256='a'*64))['gate']['estado']=='inconclusivo'
    gerar(p,4000,20);assert m.resumir(m.ler(p),dict(deck_fisico=True,cena='navio',build_sha256='a'*64))['gate']['estado']=='reprovado'

def test_gap(tmp_path):
    p=tmp_path/'f.csv';gerar(p,4);lines=p.read_text().splitlines();p.write_text('\n'.join(lines[:2]+lines[3:]))
    with pytest.raises(ValueError):m.ler(p)
