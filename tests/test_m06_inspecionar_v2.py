import pytest
from dc import inspecionar_v2 as m
import json
from types import SimpleNamespace
def fmt(id,**campos):return dict(id=id,campos=campos)
def test_cli(capsys):
    seen=[]
    def load(n):seen.append(n);return SimpleNamespace(info=lambda p:{'title_id':'X'})
    assert m.main(['x','--json'],identificar=lambda p:[fmt('iso9660'),fmt('ps3_disc_candidate')],importar=load)==0;assert seen==['dc.ps3_disco'];assert json.loads(capsys.readouterr().out)['resumo']=={'title_id':'X'}
    assert m.main(['x'],identificar=lambda p:[fmt('png_ihdr')])==3;capsys.readouterr()
    assert m.main(['x','--json'],identificar=lambda p:[fmt('ps4_pkg')],importar=lambda n:SimpleNamespace(listar=lambda p:list(range(200))))==0;assert json.loads(capsys.readouterr().out)['resumo']==dict(total=200,entradas=list(range(100)))
    def missing(n):raise ModuleNotFoundError(n)
    assert m.main(['x'],identificar=lambda p:[fmt('pbp')],importar=missing)==3;capsys.readouterr()
    def bad(p):raise ValueError('corrupt')
    assert m.main(['x'],identificar=lambda p:[fmt('iso9660')],importar=lambda n:SimpleNamespace(resumir=bad))==2

# Oráculo original, import redirecionado à rota alternativa (sem alterar original).
import json
from types import SimpleNamespace
from dc import inspecionar_v2 as m
def fmt_original(id,**campos):return dict(id=id,campos=campos)
def test_precedencia(capsys):
    seen=[]
    def load(n):seen.append(n);return SimpleNamespace(info=lambda p:{'title_id':'X'})
    assert m.main(['x','--json'],identificar=lambda p:[fmt_original('iso9660'),fmt_original('ps3_disc_candidate')],importar=load)==0
    assert seen==['dc.ps3_disco'];assert json.loads(capsys.readouterr().out)['resumo']=={'title_id':'X'}
def test_sem_leitor(capsys):
    assert m.main(['x','--json'],identificar=lambda p:[fmt_original('png_ihdr')])==3;assert 'erro' in json.loads(capsys.readouterr().out)
def test_pkg_e_lista(capsys):
    assert m.main(['x','--json'],identificar=lambda p:[fmt_original('npdrm_pkg',pkg_type=2)])==3;capsys.readouterr()
    assert m.main(['x','--json'],identificar=lambda p:[fmt_original('ps4_pkg')],importar=lambda n:SimpleNamespace(listar=lambda p:list(range(200))))==0
    r=json.loads(capsys.readouterr().out);assert r['resumo']==dict(total=200,entradas=list(range(100)))
def test_modulo_pendente(capsys):
    def load(n):raise ModuleNotFoundError(n)
    assert m.main(['x'],identificar=lambda p:[fmt_original('pbp')],importar=load)==3

def test_iso_generica(capsys):
    seen=[]
    def load(n):seen.append(n);return SimpleNamespace(resumir=lambda p:{'volume':'OUTRO'})
    assert m.main(['x','--json'],identificar=lambda p:[fmt_original('iso9660')],importar=load)==0
    assert seen==['dc.iso_pvd']
