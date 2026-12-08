import pytest,shlex
from dc import motor_ps2_config as m

def perfil(j,serial):
    return dict(jogo=j,serial=serial,elf_sha256='a'*64,elf_sha1=None,overlays=None,patches=None,escala=None,texturas=None)

@pytest.mark.parametrize('j,serial,opts,extra',[
 ('gow1','SCUS_973.99',['--fullscreen','--widescreen'],'PS2_PCSX2GS_WIDE'),
 ('gow2','SCUS-97481',['--fullscreen','--widescreen'],'PS2_PCSX2GS_WIDE'),
 ('dmc3','SLUS-21361',['--fullscreen','--ntsc'],None),
 ('sotc','SCUS-97472',['--fullscreen'],'PS2_PCSX2GS_TEX_BASE')])
def test_perfis(j,serial,opts,extra):
    root='/home/deck/native/ps2-auto';p=m.planejar(perfil(j,serial),root,pasta_execucao=root+'/work/dc-runs/x')
    assert p['opcoes']==opts and p['env']['PS2_GS']=='pcsx2' and p['env']['PS2_SCALE']=='2'
    assert p['ps2run_argv'][0]==f'{root}/build/native-{j}/ps2run'
    assert p['disco']==f'{root}/games/{j}/disc.iso' and p['memcard'].startswith(root+'/work/dc-runs/x/')
    assert p['argv'][:6]==['distrobox','enter','dcbuild','--','bash','-lc']
    assert '--no-record' in p['ps2run_argv'] and p['env']['PS2_QUEDAS'].endswith('/quedas.log')
    if extra:assert p['env'][extra]=='1'
    assert p['identidade_confirmada'] and p['env']['PS2_PCSX2GS_TEX'].endswith('/tex_hd')

def test_identidade_e_limites():
    r='/home/deck/native/ps2-auto'
    assert m.planejar(perfil('dmc3','SLES_541.86'),r)['opcoes']==['--fullscreen','--pal']
    with pytest.raises(ValueError):m.planejar(perfil('dmc3','SLES_999.99'),r)
    assert not m.planejar(perfil('gow2',None),r)['identidade_confirmada']
    with pytest.raises(ValueError):m.planejar(perfil('gow1','SCUS-97399'),r,pasta_execucao='/tmp/x')
    with pytest.raises(ValueError):m.planejar(perfil('gow1','SCUS-97399'),r,mesh_swap=r+'/games/gow1/../gow2')
    with pytest.raises(ValueError):m.planejar(perfil('gow1','SCUS-97399'),r,opcoes_env={'PATH':0})

def test_atalhos(tmp_path):
    r='/home/deck/native/ps2-auto';p=perfil('gow1','SCUS-97399')
    a=m.atalhos(p,r,tmp_path,mesh_swap=r+'/games/gow1/mesh com espaço',cutscene_hd=r+'/games/gow1/cutscene')
    from pathlib import Path
    assert Path(a['sh']).read_text().startswith('#!/bin/sh\nexec distrobox')
    assert 'PS2_MESH_SWAP' in Path(a['sh']).read_text()
    assert 'Type=Application' in Path(a['desktop']).read_text()
    assert b'\r' not in Path(a['sh']).read_bytes()
    with pytest.raises(ValueError):m.atalhos(p,r,tmp_path)
