import pytest
from dc import ee_mmi_arit as m
def test_lanes():
 assert m.operar('PADDB',0xff,1)==0
 assert m.operar('PADDH',0xffff,1)==0
 assert m.operar('PSUBW',0,1)==0xffffffff
 assert m.operar('PADDB',0x0102,0x0304)==0x0406
 with pytest.raises(ValueError):m.operar('PADDB',-1,1)
