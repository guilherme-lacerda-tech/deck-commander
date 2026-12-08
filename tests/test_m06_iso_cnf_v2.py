import pytest
from dc import iso_cnf_v2 as m
from unittest.mock import patch
def test_parse():
    assert m.interpretar(b'BOOT2 = cdrom0:\\SLUS_123.45;1\r\nVER = 1.02\nBOOT=other')==dict(boot='cdrom0:\\SLUS_123.45;1',versao='1.02',title_id='SLUS-12345')
    assert m.interpretar(b'BOOT=x')['title_id'] is None
    with pytest.raises(ValueError):m.interpretar(b'x'*65537)
def test_read(tmp_path):
    p=tmp_path/'i';p.write_bytes(bytes(2048)+b'VER=1')
    with patch.object(m,'localizar',return_value=dict(lba=1,tamanho=5,diretorio=False)):
        assert m.ler_system_cnf(p)['versao']=='1'
    with patch.object(m,'localizar',side_effect=ValueError('endian')):
        with pytest.raises(ValueError):m.ler_system_cnf(p)
