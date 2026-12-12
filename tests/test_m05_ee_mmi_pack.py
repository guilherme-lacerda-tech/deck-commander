import pytest
from dc import ee_mmi_pack as m
def test_pack():
 assert m.operar('PEXTLB',0x0201,0x0403)==0x02040103
 assert m.operar('PEXTUW',1<<96,2<<64)==(1<<96)|2
 assert m.operar('PCPYLD',3,4)==3<<64|4
 assert m.operar('PCPYUD',3<<64,4<<64)==4<<64|3
