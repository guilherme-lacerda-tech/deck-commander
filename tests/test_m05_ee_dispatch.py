import pytest
from dc import ee_dispatch as m
def test_dispatch():
 assert m.resolver(4,{4:'f_4'})=='f_4'
 with pytest.raises(KeyError):m.resolver(8,{4:'f_4'})
 with pytest.raises(ValueError):m.emitir({4:'x();evil'})
 s=m.emitir({8:'b',4:'a'});assert s.index('a()')<s.index('b()') and 'default' in s
