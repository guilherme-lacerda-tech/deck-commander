import pytest
from dc.ps4_vm_guard_local import validar_segmentos

def test_accepts_disjoint_rx_and_rw():
    assert validar_segmentos([(0, 4096, 'rx'), (4096, 4096, 'rw')]) is True

def test_rejects_overlapping_write_execute():
    with pytest.raises(ValueError): validar_segmentos([(0, 4096, 'rx'), (2048, 4096, 'rw')])

def test_rejects_wx_invalid_and_overflow():
    for segments in [[(0, 4096, 'wx')], [(0, 0, 'r')], [(2**64 - 1, 2, 'r')]]:
        with pytest.raises(ValueError): validar_segmentos(segments)
