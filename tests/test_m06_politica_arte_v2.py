import pytest
from dc import politica_arte_v2 as m
def test_policy():
    assert m.decidir('PS2','modernizar');assert not m.decidir('PS4','modernizar');assert not m.decidir('ps3','modernizar');assert m.decidir('ps4','otimizar')
    with pytest.raises(ValueError):m.decidir('desconhecida','modernizar')
