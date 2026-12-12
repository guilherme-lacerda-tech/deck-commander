import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.pkg_auditoria import veredito
    from dc.pkg_auditoria import veredito
    base = {'plataforma': 'ps4', 'completo': True, 'integro': True, 'formato': 'ps4_pasta', 'adaptador': 'ps4_pasta', 'protegido': False, 'executavel': 'claro'}
    assert veredito(base) == {'reaproveitavel': True, 'recuperacao': 'pronto', 'novo_dump': False, 'motivo': 'ok'}
    assert veredito({**base, 'completo': False, 'integro': False})['motivo'] == 'arquivo_incompleto'
    v = veredito({**base, 'integro': False})
    assert v == {'reaproveitavel': False, 'recuperacao': 'baixar_de_novo', 'novo_dump': False, 'motivo': 'falha_integridade'}
    assert veredito({**base, 'integro': None})['reaproveitavel'] is True
    assert veredito({**base, 'formato': None})['recuperacao'] == 'investigar_formato'
    assert veredito({**base, 'adaptador': None})['motivo'] == 'adaptador_indisponivel'
