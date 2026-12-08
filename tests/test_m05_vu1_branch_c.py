import pytest
from dc import vu1_branch_c as m
import struct,shutil,subprocess
from dc.vu1_decode import decodificar
def test_branch(tmp_path):
 cc=shutil.which('cc') or shutil.which('gcc') or shutil.which('clang')
 if not cc:pytest.skip('compiler')
 add=(8<<21)|(2<<16)|(1<<11)|(1<<6)|0x28
 # B target pc24; delay adds; skipped pc16 also adds; target adds once.
 pairs=decodificar(struct.pack('<'+'II'*4,0x40000002,0x2ff,0x8000033c,add,0x8000033c,add,0x8000033c,add))
 code=m.emitir(pairs);p=tmp_path/'t.c';e=tmp_path/'t.exe';p.write_text(code+'\nint main(void){float v[32][4]={{0},{1},{3}};return !(vu_branch(v,3)==0&&v[1][0]==7);}')
 subprocess.run([cc,str(p),'-o',str(e)],check=True,timeout=20);subprocess.run([str(e)],check=True,timeout=5)
 with pytest.raises(ValueError):m.emitir(pairs[:1])
