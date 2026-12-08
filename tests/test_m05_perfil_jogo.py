import pytest
from dc import perfil_jogo as m
def test_profile():
 p=dict(jogo='x',serial=None,elf_sha256=None,elf_sha1=None,overlays=None,patches=None,escala=None,texturas=None)
 assert m.validar(p)==p and m.validar(p) is not p
 with pytest.raises(ValueError):m.validar(dict(p,elf_sha256='902c543e'))
 with pytest.raises(ValueError):m.validar(dict(p,escala=True))
