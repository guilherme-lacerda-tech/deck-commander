"""Opt-in. Lê somente cabeçalhos, tabela pública e PARAM.SFO em claro."""
import os
from pathlib import Path
import pytest


def root():
    env=os.environ.get('DC_ACERVO_REAL')
    if not env:pytest.skip('DC_ACERVO_REAL nao configurado')
    p=Path(env)
    if not p.is_dir():pytest.skip('acervo indisponivel')
    return p


def ascension(name):
    p=Path(os.environ.get('DC_ASCENSION_DIR',str(root()/'God of War - Ascension [USA. Uncensored]')))/name
    if not p.is_file():pytest.skip(f'fixture ausente: {p.name}')
    return p


def test_real_ascension_iso():
    p=ascension('[God of War - Ascension]-BCUS98232.iso')
    from dc import receitas_formato
    with p.open('rb') as f:
        h=f.read(16)
        assert int.from_bytes(h[0:4],'big')>=1
        assert int.from_bytes(h[8:12],'big')==0 and int.from_bytes(h[12:16],'big')==0xbff
        # Limite do cabeçalho bem antes do fim da primeira regiao clara.
        f.seek(0);b=f.read(0x8084)
    r={x['id']:x['campos'] for x in receitas_formato.identificar(b)}
    assert r['iso9660']['volume']=='PS3VOLUME'
    assert r['iso9660']['blocos']==17701760 and r['iso9660']['bloco_bytes']==2048
    assert r['ps3_disc_candidate']['ultimo_lba_claro']==0xbff
    assert p.stat().st_size==36253204480


def test_real_ascension_pkg():
    p=ascension('[God of War - Ascension - 01.12_Online Pass]-BCUS98232.pkg')
    from dc import receitas_formato
    with p.open('rb') as f:b=f.read(96)
    r={x['id']:x['campos'] for x in receitas_formato.identificar(b)}['npdrm_pkg']
    assert r['pkg_type']==1 and r['item_count']==28
    assert r['content_id']=='UP9000-BCUS98232_00-GOWABDPATCH00001'
    assert p.stat().st_size==3040938288


@pytest.mark.parametrize('count,version',[(23,'01.00'),(36,'01.09')])
def test_real_bloodborne(count,version):
    p=Path(os.environ.get('DC_BLOODBORNE_DIR',str(root()/'Bloodborne Game of the Year Edition v1.09 by MorpheusGames')))
    if not p.is_dir():pytest.skip('Bloodborne ausente')
    from dc import ps4_pkg,intake
    found=[]
    # Busca somente nesta pasta e um nível abaixo. Nunca percorre D: inteiro.
    for file in list(p.glob('*.pkg'))+list(p.glob('*/*.pkg')):
        with file.open('rb') as f:h=f.read(128)
        if len(h)==128 and h[:4]==b'\x7fCNT' and h[64:100]==b'EP9000-CUSA03173_00-BLOODBORNE0000EU' and int.from_bytes(h[16:20],'big')==count:found.append(file)
    if not found:pytest.skip(f'PKG com {count} entradas ainda ausente')
    assert len(found)==1,'mais de um PKG candidato: escolha a pasta autorizada correta'
    file=found[0];rows=ps4_pkg.listar(file);assert len(rows)==count
    sfo=[r for r in rows if r['nome'].lower()=='param.sfo' and not r['cifrada']]
    assert len(sfo)==1
    r=sfo[0];assert 20<=r['tamanho']<=65536 and 128<=r['offset']<=file.stat().st_size-r['tamanho']
    with file.open('rb') as f:f.seek(r['offset']);data=f.read(r['tamanho'])
    meta=intake.parse_sfo(data);assert meta['TITLE_ID']=='CUSA03173';assert meta.get('APP_VER',meta.get('VERSION'))==version
