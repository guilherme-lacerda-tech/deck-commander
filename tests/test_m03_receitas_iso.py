import struct as s,json
from pathlib import Path
from dc import receitas_formato as m
ROOT=Path(__file__).resolve().parents[1]
def test_iso_and_ps3():
    rs=[json.loads((ROOT/'config/receitas_formato'/f'{n}.json').read_text()) for n in ('iso9660','ps3_disc_candidate')];b=bytearray(0x8084);b[0x8000:0x8007]=b'\1CD001\1';s.pack_into('<I',b,0x8050,17701760);s.pack_into('<H',b,0x8080,2048);b[0x8028:0x8048]=b'PS2_GAME'.ljust(32,b' ');assert [x['id'] for x in m.identificar(bytes(b),receitas=rs)]==['iso9660'];b[0x8028:0x8048]=b'PS3VOLUME'.ljust(32,b' ');s.pack_into('>IIII',b,0,2,0,0,0xbff);r={x['id']:x['campos'] for x in m.identificar(bytes(b),receitas=rs)};assert r['iso9660']['blocos']==17701760 and r['ps3_disc_candidate']['ultimo_lba_claro']==0xbff;assert m.identificar(bytes(b[:100]),receitas=rs)==[]

def test_outras_receitas():
    for n,magic,minimum in [('psarc',b'PSAR',32),('cpk',b'CPK ',16),('vag',b'VAGp',48),('unityfs',b'UnityFS\0',12)]:
        r=json.loads((ROOT/'config/receitas_formato'/f'{n}.json').read_text());assert m.ler(r,magic.ljust(minimum,b'\0')) is not None;assert m.ler(r,b'?'*minimum) is None
