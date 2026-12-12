import pytest
from dc import vu1_linear_c as m
import struct,shutil,subprocess
from dc.vu1_decode import decodificar
def test_vu(tmp_path):
 cc=shutil.which('cc') or shutil.which('gcc') or shutil.which('clang')
 if not cc:pytest.skip('compiler')
 # independent lane oracle for masked vector operation
 a=[1,2,3,4];b=[5,6,7,8];expected=[a[j]+b[j] if j in (0,2) else 9 for j in range(4)]
 pairs=decodificar(struct.pack('<IIII',0x8000033c,(10<<21)|(2<<16)|(1<<11)|(3<<6)|0x28|0x40000000,0x8000033c,0x2ff))
 code=m.emitir(pairs);p=tmp_path/'t.c';e=tmp_path/'t.exe';p.write_text(code+'\nint main(void){float v[32][4]={{0},{1,2,3,4},{5,6,7,8},{9,9,9,9}};vu(v);return !('+ '&&'.join(f'v[3][{j}]=={x}' for j,x in enumerate(expected))+');}')
 subprocess.run([cc,str(p),'-o',str(e)],check=True,timeout=20);subprocess.run([str(e)],check=True,timeout=5)
 with pytest.raises(ValueError):m.emitir(pairs[:1])
