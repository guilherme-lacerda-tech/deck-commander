import pytest
from dc import fabrica_checkpoint as m
def test_checkpoint(tmp_path):
 p=tmp_path/'a'/'state.json';assert m.carregar(p)=={}
 m.gravar(p,{'x':{'fingerprint':'a'}});assert m.carregar(p)=={'x':{'fingerprint':'a'}}
 with pytest.raises(TypeError):m.gravar(p,{'x':object()})
 assert m.carregar(p)=={'x':{'fingerprint':'a'}} and list(p.parent.iterdir())==[p]
