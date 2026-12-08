from dc.ee_fpu_bits import decodificar
from dc.ee_fpu_pack import codificar
def operar(op,a,b):
    x,y=decodificar(a),decodificar(b)
    if op=='DIV':return ((a^b)&0x80000000)|0x7fffffff if y==0 else codificar(x/y)
    if op=='ADD':return codificar(x+y)
    if op=='SUB':return codificar(x-y)
    if op=='MUL':return codificar(x*y)
    raise ValueError('op inválida')
