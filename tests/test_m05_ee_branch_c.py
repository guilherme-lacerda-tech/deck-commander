import pytest
from dc import ee_branch_c as m
import shutil,subprocess
from dc.r5900_decode import decodificar
def test_branch_c(tmp_path):
 cc=shutil.which('cc') or shutil.which('gcc') or shutil.which('clang')
 if not cc:pytest.skip('compiler')
 i=decodificar(0x10220003,0x1000);s=decodificar(0x24210001,0x1004)
 p=tmp_path/'a.c';e=tmp_path/'a.exe';p.write_text('#include <stdint.h>\nint main(void){uint64_t r[32]={0};uint32_t next_pc=0;r[1]=r[2]=7;'+m.emitir(i,s)+'return !(r[1]==8 && next_pc==0x1010);}')
 subprocess.run([cc,str(p),'-o',str(e)],check=True,timeout=20);subprocess.run([str(e)],check=True,timeout=5)
 with pytest.raises(ValueError):m.emitir(i,i)
