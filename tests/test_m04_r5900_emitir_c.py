import pytest
from dc import r5900_emitir_c as m
import struct,shutil,subprocess,os
def test_formato():
 c=m.emitir(struct.pack('<II',0x24010007,0x24220001)); assert 'uint32_t' in c and 'bloco(' in c and 'r[1]' in c and 'r[2]' in c
def test_invalido():
 with pytest.raises(ValueError):m.emitir(struct.pack('<I',0x08000000))
def test_c_real(tmp_path):
 cc=shutil.which('cc') or shutil.which('gcc') or shutil.which('clang')
 if not cc:pytest.skip('compilador C indisponível; sem validação semântica')
 words=[0x2401ffff,0x24220002,0xac020000,0x8c030000,0x24000063,0x00012043]
 src=tmp_path/'x.c'; exe=tmp_path/('x.exe' if os.name=='nt' else 'x'); src.write_text(m.emitir(struct.pack('<6I',*words))+'\nint main(void){uint32_t r[32]={0}; uint8_t b[4]={0}; int k=bloco(r,b,4); return !(k==0 && r[0]==0 && r[1]==0xffffffffu && r[2]==1 && r[3]==1 && r[4]==0xffffffffu && b[0]==1 && bloco(r,b,2)==-1);}')
 subprocess.run([cc,'-std=c99',str(src),'-o',str(exe)],check=True,timeout=20); subprocess.run([str(exe)],check=True,timeout=5)
