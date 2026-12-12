import pytest
from dc import fabrica_plano as m
def test_ps3():
 a=dict(jogo='x',plataforma='PS3',arquivos=[dict(caminho='x.iso',formatos=['iso9660','ps3_disc_candidate']),dict(caminho='x.psarc',formatos=['psarc'])]);r=m.planejar(a,identificar=lambda p:[],disponivel=lambda n:n=='dc.ps3_disco');assert r['politica']=='preservar_otimizar_60fps' and r['arquivos'][0]['ferramentas']==['dc.ps3_disco'] and r['arquivos'][1]['estado']=='aguarda_ferramenta'
def test_elf():
 a=dict(jogo='x',plataforma='PS2',arquivos=[dict(caminho='x',formatos=['elf32_le'])]);assert m.planejar(a,identificar=lambda p:[],disponivel=lambda n:True)['arquivos'][0]['ferramentas']==['dc.r5900_manifesto'];a['plataforma']='PS4';assert m.planejar(a,identificar=lambda p:[],disponivel=lambda n:True)['arquivos'][0]['estado']=='sem_rota'
def test_identificar(tmp_path):
 p=tmp_path/'a';p.write_bytes(b'a');a=dict(jogo='x',plataforma='PS2',arquivos=[dict(caminho=str(p),formatos=[])]);r=m.planejar(a,identificar=lambda p:[dict(id='vag',campos={})],disponivel=lambda n:True);assert r['arquivos'][0]['ferramentas']==['dc.vag_wav']
