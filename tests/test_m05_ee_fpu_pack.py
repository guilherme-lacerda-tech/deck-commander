import pytest
from dc import ee_fpu_pack as m
import math
def test_pack():
 assert m.codificar(1+2**-24)==0x3f800000
 assert m.codificar(-2**-130)==0x80000000
 assert m.codificar(2**129)==0x7fffffff
 assert m.codificar(2**128)==0x7f800000
 with pytest.raises(ValueError): m.codificar(math.nan)
