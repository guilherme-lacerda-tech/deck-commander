import pytest

from dc.ps4.auditoria_gnm import auditar


def test_distinguish_handler_stub_and_unknown():
    source = '''{"abcdefghijk", Lib::Driver, Fn(sceGnmRender)},
{"lmnopqrstuv", "sceGnmDraw", Lib::Driver, Stub::Unreachable},'''
    entry = lambda nid: (nid, 'libSceGnmDriver', 1, 'mod', 1)
    r = auditar({'identidades': {entry('abcdefghijk'), entry('lmnopqrstuv'), entry('zyxwvutsrqp')}}, source)
    assert r['com_handler'] == [{'nid': 'abcdefghijk', 'funcao': 'sceGnmRender'}]
    assert r['com_stub'] == [{'nid': 'lmnopqrstuv', 'nome': 'sceGnmDraw', 'tipo': 'Unreachable'}]
    assert r['sem_registro_nestas_tabelas'] == ['zyxwvutsrqp']
    assert r['stub_por_tipo'] == {'Unreachable': 1}


def test_bad_or_ambiguous_source_fails_closed():
    with pytest.raises(ValueError):
        auditar({'identidades': set()}, 'wrong format')
    source = '{"abcdefghijk", Lib::Driver, Fn(fn)}, {"abcdefghijk", "fn", Lib::Driver, Stub::Missing}'
    with pytest.raises(ValueError):
        auditar({'identidades': set()}, source)
