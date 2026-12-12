import hashlib,struct
import pytest
from dc import motor_ps2_identidade as m

def iso(p,sid='SCUS_973.99',boot=None):
    b=bytearray(25*2048);elf=b'\x7fELF'+bytes(range(1,81));cnf=(f'BOOT2 = cdrom0:\\{sid};1\r\nVER = 1.00\r\n' if boot is None else boot).encode()
    def dual(v,n):return v.to_bytes(n,'little')+v.to_bytes(n,'big')
    def rec(name,lba,n,flags=0):
        name=name.encode('ascii');r=bytearray(33+len(name)+(len(name)%2==0));r[0]=len(r);r[2:10]=dual(lba,4);r[10:18]=dual(n,4);r[25]=flags;r[28:32]=dual(1,2);r[32]=len(name);r[33:33+len(name)]=name;return r
    a=16*2048;b[a:a+7]=b'\x01CD001\x01';b[a+128:a+132]=dual(2048,2);r=rec('\x00',20,2048,2);b[a+156:a+156+len(r)]=r
    a=20*2048;r=rec('\x00',20,2048,2)+rec('\x01',20,2048,2)+rec('SYSTEM.CNF;1',21,len(cnf))+rec(sid+';1',22,len(elf));b[a:a+len(r)]=r
    b[21*2048:21*2048+len(cnf)]=cnf;b[22*2048:22*2048+len(elf)]=elf;p.write_bytes(b);return elf

@pytest.mark.parametrize('j,sid',[('gow1','SCUS_973.99'),('gow2','SCUS_974.81'),('dmc3','SLUS_213.61'),('sotc','SCUS_974.72')])
def test_identidade(tmp_path,j,sid):
    p=tmp_path/'d.iso';elf=iso(p,sid);r=m.disco(p);assert r['elf_sha256']==hashlib.sha256(elf).hexdigest();assert r['elf_sha1']==hashlib.sha1(elf).hexdigest();assert m.confirmar({'jogo':j,'serial':sid},r)['serial']==m.JOGOS[j]
    with pytest.raises(ValueError):m.confirmar({'jogo':j,'elf_sha256':'0'*64},r)

def test_divergente(tmp_path):
    p=tmp_path/'d.iso';iso(p,'SLES_541.86');r=m.disco(p)
    assert m.confirmar({'jogo':'dmc3','serial':'SLES_541.86'},r)['serial']=='SLES-54186'
    with pytest.raises(ValueError):m.confirmar({'jogo':'dmc3','serial':'SLUS-21361'},r)
    iso(p,boot='BOOT2=cdrom0:\\..\\SCUS_973.99;1');
    with pytest.raises(ValueError):m.disco(p)
    iso(p);p.write_bytes(p.read_bytes()[:22*2048+2]);
    with pytest.raises(ValueError):m.disco(p)
