import pytest
from dc import deck_gargalo as m
def test_gargalo():
 a=[dict(frametime=25,gpu_load=95)]*10
 assert m.classificar(a,dict(cpu_ms=8,gpu_ms=22,espera_ms=1))=='gpu'
 assert m.classificar(a,dict(cpu_ms=8,gpu_ms=4,espera_ms=14))=='sincronizacao'
 assert m.classificar([dict(frametime=25,gpu_load=60)]*10,dict(cpu_ms=20,gpu_ms=8,espera_ms=1))=='cpu'
 assert m.classificar(a,{})=='indeterminado'
