import pytest
from dc import qualidade_pixels as m
import math
def test_identico():
 r=m.comparar(b'abc',b'abc');assert r==dict(mse=0,psnr=None,ssim_global=1);assert m.aprovar(b'abc',b'abc')
def test_erro():
 r=m.comparar(bytes([0,0]),bytes([10,10]));assert r['mse']==100 and r['psnr']==pytest.approx(10*math.log10(650.25));assert not m.aprovar(b'\0',b'\xff')
def test_invalido():
 with pytest.raises(ValueError):m.comparar(b'',b'')
