import pytest
from dc import ee_mmi_c as m
import shutil,subprocess
def test_c(tmp_path):
 cc=shutil.which('cc') or shutil.which('gcc') or shutil.which('clang')
 if not cc:pytest.skip('C compiler')
 p=tmp_path/'t.c';exe=tmp_path/'t.exe'
 p.write_text(m.emitir('PADDH')+'\nint main(void){uint8_t a[16]={255,255,2},b[16]={1,0,3};mmi(a,b,a);return !(a[0]==0 && a[1]==0 && a[2]==5);}')
 subprocess.run([cc,str(p),'-o',str(exe)],check=True,timeout=20);subprocess.run([str(exe)],check=True,timeout=5)
 with pytest.raises(ValueError):m.emitir('oops')
