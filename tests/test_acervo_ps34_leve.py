from pathlib import Path
import pytest
from tools import acervo_ps34_leve as a

def make(tmp_path):
    g=tmp_path/'Bloodborne Game of the Year Edition';g.mkdir();(g/'game.pkg').write_bytes(b'fixture');return g

def test_choose(tmp_path):
    make(tmp_path);(tmp_path/'God of War Ascension').mkdir();(tmp_path/'God of War III').mkdir();(tmp_path/'unknown').mkdir()
    found=a.choose(tmp_path)
    assert len(found['bloodborne'])==len(found['gow3'])==len(found['gow_ascension'])==1
    assert not found['re4_remake']

def test_stable(tmp_path):
    g=make(tmp_path);old=a.scan(tmp_path,clock=lambda:0);new=a.scan(tmp_path,clock=lambda:61);calls=[]
    def read(p,s,j):calls.append((p,s,j));return {'ok':True}
    r=a.compare(old,new,reader=read)['jogos']['bloodborne'][0]
    assert r['estado']=='estavel_na_observacao' and r['download_confirmado'] is False
    assert r['metadados'][0]['resumo']=={'ok':True} and len(calls)==1
    assert (g/'game.pkg').read_bytes()==b'fixture'

def test_changing(tmp_path):
    g=make(tmp_path);old=a.scan(tmp_path,clock=lambda:0);(g/'game.pkg').write_bytes(b'changed');new=a.scan(tmp_path,clock=lambda:61)
    assert a.compare(old,new,reader=lambda *a:pytest.fail('não ler'))['jogos']['bloodborne'][0]['estado']=='instavel_ou_novo'

def test_partial(tmp_path):
    g=make(tmp_path);(g/'data.part').touch();old=a.scan(tmp_path,clock=lambda:0);new=a.scan(tmp_path,clock=lambda:61)
    assert a.compare(old,new,reader=lambda *a:pytest.fail('não ler'))['jogos']['bloodborne'][0]['estado']=='marcador_incompleto'

def test_after_snapshot_change(tmp_path):
    g=make(tmp_path);old=a.scan(tmp_path,clock=lambda:0);new=a.scan(tmp_path,clock=lambda:61);(g/'game.pkg').write_bytes(b'change')
    assert a.compare(old,new,reader=lambda *a:pytest.fail('não ler'))['jogos']['bloodborne'][0]['estado']=='mudou_antes_da_leitura'

def test_after_reader_change(tmp_path):
    g=make(tmp_path);old=a.scan(tmp_path,clock=lambda:0);new=a.scan(tmp_path,clock=lambda:61)
    def read(p,*args):p.write_bytes(b'changed');return {}
    assert a.compare(old,new,reader=read)['jogos']['bloodborne'][0]['estado']=='mudou_durante_leitura'

def test_short_interval(tmp_path):
    make(tmp_path);old=a.scan(tmp_path,clock=lambda:0);new=a.scan(tmp_path,clock=lambda:1)
    with pytest.raises(ValueError):a.compare(old,new)

def test_ps3_only_region_reader():
    class Fake:
        def info(self,p):return {'volume':'PS3VOLUME','regioes':[{},{}]}
    calls=[]
    def imp(n):calls.append(n);return Fake()
    assert a.analyze('x.iso','.iso','gow3',importer=imp)['regioes']==2
    assert calls==['dc.ps3_disco']

def test_no_ps4_iso_parser():
    assert a.analyze('x.iso','.iso','bloodborne',importer=lambda n:pytest.fail('no'))=={'estado':'fora_do_escopo'}

def test_link(tmp_path):
    g=make(tmp_path)
    try:(g/'link').symlink_to(tmp_path)
    except OSError:pytest.skip('symlinks unsupported')
    with pytest.raises(ValueError):a.snapshot(g)

def test_missing_reader(tmp_path):
    make(tmp_path);old=a.scan(tmp_path,clock=lambda:0);new=a.scan(tmp_path,clock=lambda:61)
    def missing(*a):raise ImportError('not published')
    assert 'erro' in a.compare(old,new,reader=missing)['jogos']['bloodborne'][0]['metadados'][0]
