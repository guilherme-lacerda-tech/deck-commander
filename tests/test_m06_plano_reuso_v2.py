import pytest
from dc import plano_reuso_v2 as m
def test_plan():
    a=dict(jogo='gow1',serial='X',elf_sha256='a'*64);b=dict(jogo='dmc3',serial='Y',elf_sha256=None)
    def compare(x,y):return [dict(destino=1,origens=[2],classe='exato'),dict(destino=3,origens=[4,5],classe='exato'),dict(destino=6,origens=[],classe='novo')]
    assert m.planejar(a,b,{}, {},comparar=lambda *x:pytest.fail('identity'))['estado']=='identidade_pendente';b['elf_sha256']='b'*64;r=m.planejar(a,b,{}, {},comparar=compare);assert [len(r[k]) for k in ('exatas','candidatas','novas')]==[1,1,1];assert 'teste_deck' in r['faltam']
