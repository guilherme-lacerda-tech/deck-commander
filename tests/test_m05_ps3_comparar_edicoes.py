import pytest
from dc import ps3_comparar_edicoes as m
def test_edicoes():
 r=m.comparar(dict(TITLE_ID='BCUS98232',APP_VER='01.12'),dict(TITLE_ID='BCES01741',APP_VER='01.00'))
 assert not r['mesma_edicao'] and r['campos']['TITLE_ID']['estado']=='diferente' and r['campos']['tamanho_eboot']['estado']=='desconhecido'
 assert not m.comparar({}, {})['mesma_edicao']
