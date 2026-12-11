import pytest
from dc.ps4_vm_guard_local import validar_segmentos

def test_reject_boolean_and_bad_entries():
    for s in [[(True,4096,'r')],[(0,True,'r')],[None],[(0,4096,'rr')]]:
        with pytest.raises(ValueError): validar_segmentos(s)

def test_existing_policy_is_retained():
    assert validar_segmentos([(0,4096,'rx'),(4096,4096,'rw')]) is True
    with pytest.raises(ValueError): validar_segmentos([(0,4096,'rx'),(2048,4096,'rw')])
