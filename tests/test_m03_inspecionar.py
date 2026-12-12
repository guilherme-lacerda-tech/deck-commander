import json
from types import SimpleNamespace
from dc import inspecionar as m
def fmt(id,**campos):return dict(id=id,campos=campos)
def test_precedencia(capsys):
    seen=[]
    def load(n):seen.append(n);return SimpleNamespace(info=lambda p:{'title_id':'X'})
    assert m.main(['x','--json'],identificar=lambda p:[fmt('iso9660'),fmt('ps3_disc_candidate')],importar=load)==0
    assert seen==['dc.ps3_disco'];assert json.loads(capsys.readouterr().out)['resumo']=={'title_id':'X'}
def test_sem_leitor(capsys):
    assert m.main(['x','--json'],identificar=lambda p:[fmt('png_ihdr')])==3;assert 'erro' in json.loads(capsys.readouterr().out)
def test_pkg_e_lista(capsys):
    assert m.main(['x','--json'],identificar=lambda p:[fmt('npdrm_pkg',pkg_type=2)])==3;capsys.readouterr()
    assert m.main(['x','--json'],identificar=lambda p:[fmt('ps4_pkg')],importar=lambda n:SimpleNamespace(listar=lambda p:list(range(200))))==0
    r=json.loads(capsys.readouterr().out);assert r['resumo']==dict(total=200,entradas=list(range(100)))
def test_modulo_pendente(capsys):
    def load(n):raise ModuleNotFoundError(n)
    assert m.main(['x'],identificar=lambda p:[fmt('pbp')],importar=load)==3

def test_iso_generica(capsys):
    seen=[]
    def load(n):seen.append(n);return SimpleNamespace(resumir=lambda p:{'volume':'OUTRO'})
    assert m.main(['x','--json'],identificar=lambda p:[fmt('iso9660')],importar=load)==0
    assert seen==['dc.iso_pvd']
