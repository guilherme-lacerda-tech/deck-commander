import pytest
from dc import vif_unpack_words as m
import struct
def test_unpack():
 assert m.unpack(struct.pack('<hhhh',-1,2,3,4),'V4-16',1)==[[0xffffffff,2,3,4]]
 assert m.unpack(b'\xff\x80','V2-8',1,True)==[[255,128,None,None]]
 assert m.unpack(struct.pack('<III',1,2,3),'V3-32',1)==[[1,2,3,None]]
 with pytest.raises(ValueError):m.unpack(b'','V4-32',1)
