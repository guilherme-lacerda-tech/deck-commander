import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.deck_experimental import atalho
    from dc.vdf import shortcut_appid
    from dc.deck_experimental import COLECAO
    a = atalho('GoW1 nativo', '/home/deck/x/ps2run', '/home/deck/p/gow1')
    assert a['Exe'] == '"/home/deck/x/ps2run"' and a['StartDir'] == '"/home/deck/x"'
    assert a['appid'] == shortcut_appid('"/home/deck/x/ps2run"', 'GoW1 nativo')
    assert COLECAO == 'COMMANDER — TESTES EXPERIMENTAIS' and a['tags'] == [COLECAO] and a['AppName'] == 'GoW1 nativo'

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.deck_experimental import atalho
    lo = atalho('B', '/r/bb', '/p/b')['LaunchOptions']
    assert 'MANGOHUD=1' in lo and 'output_folder=/p/b/bench' in lo and 'autostart_log=1' in lo
    assert 'DC_LOG=/p/b/runtime.log' in lo and lo.rstrip().endswith('%command%')

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.deck_experimental import atalho
    for args in (('A', 'r/bb', '/p'), ('A', '/r/../bb', '/p'), ('A', '/r/bb', 'p'), (' ', '/r/bb', '/p')):
        with pytest.raises(ValueError):
            atalho(*args)
