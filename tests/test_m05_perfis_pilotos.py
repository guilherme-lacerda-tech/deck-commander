import pytest
from dc import perfis_pilotos as m
def test_pilotos():
 p=m.iniciais();assert [x['jogo'] for x in p]==['gow1','gow2','dmc3','sotc']
 assert p[0]['elf_sha1']=='6ab75f15c753ea37fd6053690f82eba93f49ba2c' and p[0]['serial']=='SCUS_973.99'
 assert p[2]['serial']=='SLES_541.86' and all(x['elf_sha256'] is None for x in p) and p[3]['serial'] is None
