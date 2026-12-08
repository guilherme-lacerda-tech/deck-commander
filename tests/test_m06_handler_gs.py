import pytest
from dc import handler_gs as m
import os
def test_gs():
    p=dict(plataforma='ps2',serial='SCUS_973.99',gs='pcsx2',escala=2,texturas='/tmp/t'); before=dict(os.environ);assert m.variaveis(p)==dict(PS2_GS='pcsx2',PS2_SCALE='2',PS2_PCSX2GS_SERIAL='SCUS-97399',PS2_PCSX2GS_TEX='/tmp/t');assert dict(os.environ)==before
    p['escala']=None
    with pytest.raises(ValueError):m.variaveis(p)
