import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps4.perfil_execucao import plano
    jogo = {'title_id': 'CUSA03173', 'versao': '01.09', 'pasta': '/g/bb'}
    rt = {'executavel': '/rt/bbport', 'versoes_aceitas': ['01.09'], 'nome': 'bbport'}
    with pytest.raises(ValueError, match='01.00'):
        plano(dict(jogo, versao='01.00'), rt, '/p')
