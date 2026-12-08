import pytest
from dc import ps3_plano_analise as m
def test_plan():
 r=dict(serial='BCES01741',versao='1.00');a=m.planejar('BCUS98232','1.12',[dict(tipo='SCE')],r)
 assert a['estado']=='bloqueado' and a['motivos']==['edicao_divergente','payload_nao_analisado']
 assert m.planejar('BCES01741','1.00',[dict(tipo='ELF')],r)['estado']=='somente_analise'
