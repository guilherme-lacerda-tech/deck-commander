import struct as s
import pytest
from dc import stfs_tabela_v3 as m
def imagem(p, magic=b'LIVE', flags=1, first=0):
    aligned = 0x4000
    base = aligned + (first + (1 if flags else 2))*4096
    b = bytearray(base+4096)
    b[:4] = magic                          # assinatura de quatro bytes
    s.pack_into('>I',b,0x340,aligned)       # header size, BE
    b[0x379] = 0x24                       # descritor em offset FIXO
    b[0x37b] = flags                      # bit 0: uma cópia hash
    s.pack_into('<H',b,0x37c,1)            # um bloco de tabela
    b[0x37e:0x381] = first.to_bytes(3,'little') # primeiro bloco lógico
    p.write_bytes(b)
    return p,base

def registro(nome, diretorio, tamanho, pai, bloco):
    r=bytearray(64)
    r[:len(nome)]=nome                        # bytes nome
    r[40]=len(nome)|(128 if diretorio else 0) # comprimento/flag
    r[47:50]=bloco.to_bytes(3,'little')       # LE24
    s.pack_into('>H',r,50,pai)                # índice físico BE16
    s.pack_into('>I',r,52,tamanho)            # tamanho BE32
    return r

def tabela():
    b=bytearray(4096)
    b[:64]=registro(b'dir',True,0,65535,0)
    # registro físico 1 é vazio: NÃO compactar índices
    b[128:192]=registro(b'a',False,99,0,4)
    return b

def image(p,magic=b'LIVE',flags=1):
    p,base=imagem(p,magic,flags)
    with p.open('r+b') as f: f.seek(base); f.write(tabela())
    return p,base
def test_layouts(tmp_path):
    for magic,flags in [(b'LIVE',1),(b'CON ',0),(b'PIRS',1)]:
        p,_=image(tmp_path/'x',magic,flags)
        assert m.listar(p)==[dict(nome='dir',diretorio=True,tamanho=0,bloco=0),dict(nome='dir/a',diretorio=False,tamanho=99,bloco=4)]
def test_invalid_parent(tmp_path):
    p,o=image(tmp_path/'x'); b=bytearray(p.read_bytes()); s.pack_into('>H',b,o+50,0); p.write_bytes(b)
    with pytest.raises(ValueError):m.listar(p)
def test_unsupported(tmp_path):
    p,o=image(tmp_path/'x'); b=bytearray(p.read_bytes()); s.pack_into('<H',b,0x37c,2);p.write_bytes(b)
    with pytest.raises(ValueError):m.listar(p)
