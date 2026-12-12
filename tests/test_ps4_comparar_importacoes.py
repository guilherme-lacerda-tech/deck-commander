import pytest

from dc.ps4.comparar_importacoes import comparar, gnm_no_codigo


def test_identidade_inclui_versao_biblioteca_e_modulo():
    a = {'identidades': {('N', 'libA', 1, 'modA', 1), ('M', 'libA', 1, 'modA', 1)}, 'nao_resolvidas': []}
    b = {'identidades': {('N', 'libA', 1, 'modA', 1), ('M', 'libA', 2, 'modA', 1)}, 'nao_resolvidas': ['indeterminado']}
    result = comparar(a, b)
    assert result['identidades_compartilhadas'] == 1
    assert result['bibliotecas_compartilhadas'] == {'libA': 1}
    assert result['identidades_nao_decodificadas'] == [0, 1]


def test_triagem_gnm_nao_confunde_formato_sem_tabela_com_lista_vazia():
    a = {'identidades': {('abcdefghijk', 'libSceGnmDriver', 1, 'module', 1),
                         ('zyxwvutsrqp', 'libSceGnmDriver', 1, 'module', 1)}}
    result = gnm_no_codigo(a, '{"abcdefghijk", Lib::Driver, Fn(sceGnmExample)}')
    assert result['presentes_na_tabela'] == 1
    assert result['candidatos_nao_encontrados'] == ['zyxwvutsrqp']
    with pytest.raises(ValueError):
        gnm_no_codigo(a, '// no matching source table')
