import pytest
from dc import ee_delay as m
from dc.r5900_decode import decodificar
def test_delay():
 r=[0]*32;r[1]=2**32;r[2]=0
 assert m.planejar(decodificar(0x10220003,0x1000),r)=={'slot':0x1004,'proximo':0x1008,'link':None}
 r[2]=2**32
 assert m.planejar(decodificar(0x10220003,0x1000),r)['proximo']==0x1010
 assert m.planejar(decodificar(0x0c000040,0x1000),r)['link']==[31,0x1008]
