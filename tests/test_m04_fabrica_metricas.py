import pytest
from dc import fabrica_metricas as m
import json
def test_counts(tmp_path):
 f,p=tmp_path/'fila.json',tmp_path/'metricas.jsonl';f.write_text(json.dumps([dict(id='a',estado='CONCLUIDA'),dict(id='b',estado='PENDENTE')]));p.write_text('\n'.join(json.dumps(dict(equipamento='ps4',passou=b,duracao_s=s,tokens_saida=7)) for b,s in [(False,1),(True,2)])+'\n{bad\n');r=m.resumir(f,p);assert r['fila']=={'CONCLUIDA':1,'PENDENTE':1};assert r['por_equipamento']['ps4']==dict(tentativas=2,aprovadas=1,segundos=3,tokens=14);assert r['linhas_invalidas']==1 and r['concluidas_unicas']==1
def test_vazio(tmp_path):
 f=tmp_path/'f';f.write_text('[]');assert m.resumir(f,tmp_path/'missing')['por_equipamento']=={}
def test_bad(tmp_path):
 f=tmp_path/'f';f.write_text('{}')
 with pytest.raises(ValueError):m.resumir(f,tmp_path/'missing')
