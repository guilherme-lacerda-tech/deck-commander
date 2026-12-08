import pytest
from dc import inspecao_rota_v2 as m
def fmt(id,**campos):return dict(id=id,campos=campos)
def test_route():
    assert m.rota([fmt('iso9660'),fmt('ps3_disc_candidate')])==('dc.ps3_disco','info');assert m.rota([fmt('iso9660'),fmt('ps2_iso')])==('dc.iso9660_leitor','ler_system_cnf')
    assert m.rota([fmt('npdrm_pkg',pkg_type=2)]) is None;assert m.rota([fmt('npdrm_pkg',pkg_type=1)])==('dc.ps3_pkg','listar');assert m.rota([fmt('png_ihdr')]) is None
