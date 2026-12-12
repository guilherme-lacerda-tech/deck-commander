import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = '"""Opt-in. Lê somente cabeçalhos, tabela pública e PARAM.SFO em claro."""\nimport os\nfrom pathlib import Path\nimport pytest\n\n\ndef root():\n    env=os.environ.get(\'DC_ACERVO_REAL\')\n    if not env:pytest.skip(\'DC_ACERVO_REAL nao configurado\')\n    p=Path(env)\n    if not p.is_dir():pytest.skip(\'acervo indisponivel\')\n    return p\n\n\ndef ascension(name):\n    p=Path(os.environ.get(\'DC_ASCENSION_DIR\',str(root()/\'God of War - Ascension [USA. Uncensored]\')))/name\n    if not p.is_file():pytest.skip(f\'fixture ausente: {p.name}\')\n    return p\n\n\ndef test_real_ascension_iso():\n    p=ascension(\'[God of War - Ascension]-BCUS98232.iso\')\n    from dc import receitas_formato\n    with p.open(\'rb\') as f:\n        h=f.read(16)\n        assert int.from_bytes(h[0:4],\'big\')>=1\n        assert int.from_bytes(h[8:12],\'big\')==0 and int.from_bytes(h[12:16],\'big\')==0xbff\n        # Limite do cabeçalho bem antes do fim da primeira regiao clara.\n        f.seek(0);b=f.read(0x8084)\n    r={x[\'id\']:x[\'campos\'] for x in receitas_formato.identificar(b)}\n    assert r[\'iso9660\'][\'volume\']==\'PS3VOLUME\'\n    assert r[\'iso9660\'][\'blocos\']==17701760 and r[\'iso9660\'][\'bloco_bytes\']==2048\n    assert r[\'ps3_disc_candidate\'][\'ultimo_lba_claro\']==0xbff\n    assert p.stat().st_size==36253204480\n\n\ndef test_real_ascension_pkg():\n    p=ascension(\'[God of War - Ascension - 01.12_Online Pass]-BCUS98232.pkg\')\n    from dc import receitas_formato\n    with p.open(\'rb\') as f:b=f.read(96)\n    r={x[\'id\']:x[\'campos\'] for x in receitas_formato.identificar(b)}[\'npdrm_pkg\']\n    assert r[\'pkg_type\']==1 and r[\'item_count\']==28\n    assert r[\'content_id\']==\'UP9000-BCUS98232_00-GOWABDPATCH00001\'\n    assert p.stat().st_size==3040938288\n\n\n@pytest.mark.parametrize(\'count,version\',[(23,\'01.00\'),(36,\'01.09\')])\ndef test_real_bloodborne(count,version):\n    p=Path(os.environ.get(\'DC_BLOODBORNE_DIR\',str(root()/\'Bloodborne Game of the Year Edition v1.09 by MorpheusGames\')))\n    if not p.is_dir():pytest.skip(\'Bloodborne ausente\')\n    from dc import ps4_pkg,intake\n    found=[]\n    # Busca somente nesta pasta e um nível abaixo. Nunca percorre D: inteiro.\n    for file in list(p.glob(\'*.pkg\'))+list(p.glob(\'*/*.pkg\')):\n        with file.open(\'rb\') as f:h=f.read(128)\n        if len(h)==128 and h[:4]==b\'\\x7fCNT\' and h[64:100]==b\'EP9000-CUSA03173_00-BLOODBORNE0000EU\' and int.from_bytes(h[16:20],\'big\')==count:found.append(file)\n    if not found:pytest.skip(f\'PKG com {count} entradas ainda ausente\')\n    assert len(found)==1,\'mais de um PKG candidato: escolha a pasta autorizada correta\'\n    file=found[0];rows=ps4_pkg.listar(file);assert len(rows)==count\n    sfo=[r for r in rows if r[\'nome\'].lower()==\'param.sfo\' and not r[\'cifrada\']]\n    assert len(sfo)==1\n    r=sfo[0];assert 20<=r[\'tamanho\']<=65536 and 128<=r[\'offset\']<=file.stat().st_size-r[\'tamanho\']\n    with file.open(\'rb\') as f:f.seek(r[\'offset\']);data=f.read(r[\'tamanho\'])\n    meta=intake.parse_sfo(data);assert meta[\'TITLE_ID\']==\'CUSA03173\';assert meta.get(\'APP_VER\',meta.get(\'VERSION\'))==version\n'
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_real_m03_acervo.py>', 'exec'), _ns)
    _f = _ns['test_real_ascension_iso']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c2():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = '"""Opt-in. Lê somente cabeçalhos, tabela pública e PARAM.SFO em claro."""\nimport os\nfrom pathlib import Path\nimport pytest\n\n\ndef root():\n    env=os.environ.get(\'DC_ACERVO_REAL\')\n    if not env:pytest.skip(\'DC_ACERVO_REAL nao configurado\')\n    p=Path(env)\n    if not p.is_dir():pytest.skip(\'acervo indisponivel\')\n    return p\n\n\ndef ascension(name):\n    p=Path(os.environ.get(\'DC_ASCENSION_DIR\',str(root()/\'God of War - Ascension [USA. Uncensored]\')))/name\n    if not p.is_file():pytest.skip(f\'fixture ausente: {p.name}\')\n    return p\n\n\ndef test_real_ascension_iso():\n    p=ascension(\'[God of War - Ascension]-BCUS98232.iso\')\n    from dc import receitas_formato\n    with p.open(\'rb\') as f:\n        h=f.read(16)\n        assert int.from_bytes(h[0:4],\'big\')>=1\n        assert int.from_bytes(h[8:12],\'big\')==0 and int.from_bytes(h[12:16],\'big\')==0xbff\n        # Limite do cabeçalho bem antes do fim da primeira regiao clara.\n        f.seek(0);b=f.read(0x8084)\n    r={x[\'id\']:x[\'campos\'] for x in receitas_formato.identificar(b)}\n    assert r[\'iso9660\'][\'volume\']==\'PS3VOLUME\'\n    assert r[\'iso9660\'][\'blocos\']==17701760 and r[\'iso9660\'][\'bloco_bytes\']==2048\n    assert r[\'ps3_disc_candidate\'][\'ultimo_lba_claro\']==0xbff\n    assert p.stat().st_size==36253204480\n\n\ndef test_real_ascension_pkg():\n    p=ascension(\'[God of War - Ascension - 01.12_Online Pass]-BCUS98232.pkg\')\n    from dc import receitas_formato\n    with p.open(\'rb\') as f:b=f.read(96)\n    r={x[\'id\']:x[\'campos\'] for x in receitas_formato.identificar(b)}[\'npdrm_pkg\']\n    assert r[\'pkg_type\']==1 and r[\'item_count\']==28\n    assert r[\'content_id\']==\'UP9000-BCUS98232_00-GOWABDPATCH00001\'\n    assert p.stat().st_size==3040938288\n\n\n@pytest.mark.parametrize(\'count,version\',[(23,\'01.00\'),(36,\'01.09\')])\ndef test_real_bloodborne(count,version):\n    p=Path(os.environ.get(\'DC_BLOODBORNE_DIR\',str(root()/\'Bloodborne Game of the Year Edition v1.09 by MorpheusGames\')))\n    if not p.is_dir():pytest.skip(\'Bloodborne ausente\')\n    from dc import ps4_pkg,intake\n    found=[]\n    # Busca somente nesta pasta e um nível abaixo. Nunca percorre D: inteiro.\n    for file in list(p.glob(\'*.pkg\'))+list(p.glob(\'*/*.pkg\')):\n        with file.open(\'rb\') as f:h=f.read(128)\n        if len(h)==128 and h[:4]==b\'\\x7fCNT\' and h[64:100]==b\'EP9000-CUSA03173_00-BLOODBORNE0000EU\' and int.from_bytes(h[16:20],\'big\')==count:found.append(file)\n    if not found:pytest.skip(f\'PKG com {count} entradas ainda ausente\')\n    assert len(found)==1,\'mais de um PKG candidato: escolha a pasta autorizada correta\'\n    file=found[0];rows=ps4_pkg.listar(file);assert len(rows)==count\n    sfo=[r for r in rows if r[\'nome\'].lower()==\'param.sfo\' and not r[\'cifrada\']]\n    assert len(sfo)==1\n    r=sfo[0];assert 20<=r[\'tamanho\']<=65536 and 128<=r[\'offset\']<=file.stat().st_size-r[\'tamanho\']\n    with file.open(\'rb\') as f:f.seek(r[\'offset\']);data=f.read(r[\'tamanho\'])\n    meta=intake.parse_sfo(data);assert meta[\'TITLE_ID\']==\'CUSA03173\';assert meta.get(\'APP_VER\',meta.get(\'VERSION\'))==version\n'
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_real_m03_acervo.py>', 'exec'), _ns)
    _f = _ns['test_real_ascension_pkg']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.intake import resumir_entradas
    r=resumir_entradas([{'nome':'a.DDS','tamanho':100},{'nome':'b.png','tamanho':50},{'nome':'c.ogg','tamanho':200},{'nome':'d.bik','tamanho':300},{'nome':'e.glb','tamanho':400},{'nome':'f.txt','tamanho':10}]);assert r['total_entradas']==6;assert r['total_bytes']==1060;assert r['grupos']['texturas']=={'entradas':2,'bytes':150};assert r['grupos']['audio']=={'entradas':1,'bytes':200};assert r['grupos']['video']=={'entradas':1,'bytes':300};assert r['grupos']['malhas']=={'entradas':1,'bytes':400};assert r['grupos']['desconhecido']=={'entradas':1,'bytes':10};assert r['grupos']['cifrado']=={'entradas':0,'bytes':0}

def test_ancora_c4():
    import pytest  # noqa: F401
    from dc.intake import resumir_entradas
    r=resumir_entradas([{'nome':'a.dds','tamanho':100,'cifrada':True},{'nome':'b.wav','tamanho':20,'cifrada':True}]);assert r['grupos']['cifrado']=={'entradas':2,'bytes':120};assert r['grupos']['texturas']['entradas']==0;assert r['grupos']['audio']['entradas']==0;assert r['certificado'] is False;assert 'VRAM' in r['metodo'] and 'FPS' in r['metodo']

def test_ancora_c5():
    import pytest  # noqa: F401
    from dc.intake import resumir_entradas
    try:
     resumir_entradas([{'nome':'a.dds','tamanho':-1}]);assert False,'devia rejeitar tamanho negativo'
    except ValueError:
     pass
    try:
     resumir_entradas([{'nome':'a.dds','tamanho':'100'}]);assert False,'devia rejeitar tamanho nao-int'
    except ValueError:
     pass
