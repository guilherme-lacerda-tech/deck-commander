import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps4.perfil_execucao import plano
    jogo = {'title_id': 'CUSA03173', 'versao': '01.09', 'pasta': '/g/bb'}
    rt = {'executavel': '/rt/bbport', 'versoes_aceitas': ['01.09'], 'nome': 'bbport'}
    with pytest.raises(ValueError, match='01.00'):
        plano(dict(jogo, versao='01.00'), rt, '/p')

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.ps4.perfil_execucao import plano
    jogo = {'title_id': 'CUSA03173', 'versao': '01.09', 'pasta': '/g/bb'}
    rt = {'executavel': '/rt/bbport', 'versoes_aceitas': ['01.09', '01.00'], 'nome': 'bbport'}
    p = plano(jogo, rt, '/p')
    assert p['perfil'] == '/p/CUSA03173/01.09' and p['log'] == '/p/CUSA03173/01.09/runtime.log'
    assert p['mangohud_csv_dir'] == '/p/CUSA03173/01.09/bench'
    assert p['argv'] == ['/rt/bbport', '/g/bb/eboot.bin']
    assert plano(dict(jogo, versao='01.00'), rt, '/p')['perfil'] != p['perfil']

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.ps4.perfil_execucao import plano
    jogo = {'title_id': 'CUSA03173', 'versao': '01.09', 'pasta': '/g/bb'}
    rt = {'executavel': '/rt/bbport', 'versoes_aceitas': ['01.09'], 'nome': 'bbport'}
    e = plano(jogo, rt, '/p')['env']
    assert e['MANGOHUD'] == '1' and e['HOME'] == '/p/CUSA03173/01.09/home'
    assert 'output_folder=/p/CUSA03173/01.09/bench' in e['MANGOHUD_CONFIG'] and 'autostart_log=1' in e['MANGOHUD_CONFIG']
    assert 'PATH' not in e and 'USERPROFILE' not in e

def test_ancora_c4():
    import pytest  # noqa: F401
    from dc.ps4.perfil_execucao import plano
    rt = {'executavel': '/rt/bbport', 'versoes_aceitas': ['01.09'], 'nome': 'bbport'}
    with pytest.raises(ValueError):
        plano({'title_id': 'XX1', 'versao': '01.09', 'pasta': '/g/bb'}, rt, '/p')
    with pytest.raises(ValueError):
        plano({'title_id': 'CUSA03173', 'versao': '01.09', 'pasta': '/g/../etc'}, rt, '/p')
