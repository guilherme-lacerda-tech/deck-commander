import pytest
from dc.ps4_vm_guard_local import validar_segmentos

def test_overlap_equal_permissions_rejected():
    with pytest.raises(ValueError): validar_segmentos([(0,4096,'r'),(2048,4096,'r')])

def test_touching_and_wx_retained():
    assert validar_segmentos([(0,4096,'rx'),(4096,4096,'rw')]) is True
    with pytest.raises(ValueError): validar_segmentos([(0,4096,'wx')])
