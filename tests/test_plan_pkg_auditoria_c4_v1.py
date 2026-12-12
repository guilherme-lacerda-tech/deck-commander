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

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.pkg_auditoria import veredito
    from dc.pkg_auditoria import veredito
    base = {'plataforma': 'ps4', 'completo': True, 'integro': True, 'formato': 'ps4_pkg', 'adaptador': 'ps4_pkg', 'protegido': True, 'executavel': 'ausente'}
    assert veredito(base) == {'reaproveitavel': False, 'recuperacao': 'dump_pelo_console', 'novo_dump': True, 'motivo': 'conteudo_protegido'}
    v = veredito({**base, 'plataforma': 'ps3'})
    assert v['novo_dump'] is False and v['recuperacao'] == 'sem_caminho_autorizado'
    assert veredito({**base, 'protegido': False})['motivo'] == 'executavel_ausente'
    assert veredito({**base, 'protegido': False, 'executavel': 'cifrado'})['motivo'] == 'executavel_cifrado'
    v = veredito({**base, 'protegido': False, 'executavel': 'indeterminado'})
    assert v == {'reaproveitavel': False, 'recuperacao': 'analisar_executavel', 'novo_dump': False, 'motivo': 'executavel_indeterminado'}

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.pkg_auditoria import veredito
    from dc.pkg_auditoria import veredito, resumo
    ok = {'plataforma': 'ps4', 'completo': True, 'integro': True, 'formato': 'f', 'adaptador': 'a', 'protegido': False, 'executavel': 'claro'}
    l = [veredito(ok), veredito(ok), veredito({**ok, 'protegido': True}), veredito({**ok, 'completo': False})]
    assert resumo(l) == {'total': 4, 'reaproveitaveis': 2, 'novo_dump': 1, 'por_motivo': {'ok': 2, 'conteudo_protegido': 1, 'arquivo_incompleto': 1}}
    assert resumo([]) == {'total': 0, 'reaproveitaveis': 0, 'novo_dump': 0, 'por_motivo': {}}

def test_ancora_c4():
    import pytest  # noqa: F401
    from dc.pkg_auditoria import veredito
    from dc.pkg_auditoria import veredito
    b = {'plataforma': 'ps4', 'completo': True, 'integro': True, 'formato': 'f', 'adaptador': 'a', 'protegido': False, 'executavel': 'claro'}
    casos = [
     ({**b, 'completo': False}, (False, 'completar_download', False, 'arquivo_incompleto')),
     ({**b, 'integro': False}, (False, 'baixar_de_novo', False, 'falha_integridade')),
     ({**b, 'formato': None}, (False, 'investigar_formato', False, 'formato_desconhecido')),
     ({**b, 'adaptador': None}, (False, 'aguardar_adaptador', False, 'adaptador_indisponivel')),
     ({**b, 'protegido': True}, (False, 'dump_pelo_console', True, 'conteudo_protegido')),
     ({**b, 'executavel': 'ausente'}, (False, 'dump_pelo_console', True, 'executavel_ausente')),
     ({**b, 'executavel': 'cifrado'}, (False, 'dump_pelo_console', True, 'executavel_cifrado')),
     ({**b, 'plataforma': 'ps3', 'executavel': 'cifrado'}, (False, 'sem_caminho_autorizado', False, 'executavel_cifrado')),
     ({**b, 'plataforma': 'ps3', 'executavel': 'ausente'}, (False, 'sem_caminho_autorizado', False, 'executavel_ausente')),
     ({**b, 'executavel': 'indeterminado'}, (False, 'analisar_executavel', False, 'executavel_indeterminado')),
     ({**b, 'executavel': None}, (False, 'analisar_executavel', False, 'executavel_indeterminado')),
     (b, (True, 'pronto', False, 'ok')),
    ]
    for item, (r, rec, nd, mot) in casos:
        assert veredito(item) == {'reaproveitavel': r, 'recuperacao': rec, 'novo_dump': nd, 'motivo': mot}, (item, veredito(item))
