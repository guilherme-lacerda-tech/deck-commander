import pytest
from dc.ps4_vm_guard_local import validar_segmentos

def test_limite_de_entrada_e_segmentos_adjacentes():
    with pytest.raises(ValueError): validar_segmentos([(i*2, 1, 'r') for i in range(4097)])
    assert validar_segmentos([(i*2, 1, 'r') for i in range(256)]) is True

def test_protecoes_anteriores():
    with pytest.raises(ValueError): validar_segmentos([(0,4096,'rx'),(2048,4096,'rw')])
    with pytest.raises(ValueError): validar_segmentos([(True,4096,'r')])
    with pytest.raises(ValueError): validar_segmentos([(0,4096,'wx')])
