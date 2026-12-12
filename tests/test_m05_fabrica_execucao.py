import pytest
from dc import fabrica_execucao as m
def test_exec(tmp_path):
 e=[dict(id='a',depende=[],fingerprint='x'),dict(id='b',depende=['a'],fingerprint='y')];p=tmp_path/'state';calls=[];h='a'*64
 fn=lambda:(calls.append(1),h)[1];ver=lambda k,s:s==h
 assert m.executar(e,'b',p,{'a':fn},ver,True)[0]['estado']=='executar' and not p.exists() and not calls
 assert m.executar(e,'b',p,{'a':fn},ver)==[dict(id='a',estado='concluido'),dict(id='b',estado='bloqueado')]
 assert m.executar(e,'b',p,{'a':fn,'b':fn},ver)==[dict(id='a',estado='reutilizar'),dict(id='b',estado='concluido')] and len(calls)==2

def test_invalidar_descendente(tmp_path):
 e=[dict(id='a',depende=[],fingerprint='new'),dict(id='b',depende=['a'],fingerprint='y')];p=tmp_path/'state';h='a'*64
 from dc.fabrica_checkpoint import gravar,carregar
 gravar(p,{'a':dict(fingerprint='old',sha256=h,verificado=True),'b':dict(fingerprint='y',sha256=h,verificado=True)})
 m.executar(e,'a',p,{'a':lambda:h},lambda k,s:True)
 assert 'b' not in carregar(p)
