import struct as s
import pytest
from dc import stfs_reg_v3 as m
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

def test_registros():
    assert m.registros(tabela())==[dict(indice=0,nome='dir',diretorio=True,tamanho=0,bloco=0,pai=65535),dict(indice=2,nome='a',diretorio=False,tamanho=99,bloco=4,pai=0)]
def test_invalidos():
    b=tabela(); b[40]=41
    with pytest.raises(ValueError): m.registros(b)
    with pytest.raises(ValueError): m.registros(bytes(4095))
    b=tabela(); b[0:3]=b'../'
    with pytest.raises(ValueError): m.registros(b)
