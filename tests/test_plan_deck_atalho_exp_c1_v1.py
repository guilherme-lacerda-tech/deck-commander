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
