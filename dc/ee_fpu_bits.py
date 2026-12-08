import math

def decodificar(bits):
    if type(bits) is not int or not 0<=bits<2**32:raise ValueError('u32 inválido')
    exp=(bits>>23)&255;sign=-1.0 if bits>>31 else 1.0
    return math.copysign(0.0,sign) if exp==0 else sign*math.ldexp(1+(bits&0x7fffff)/2**23,exp-127)
