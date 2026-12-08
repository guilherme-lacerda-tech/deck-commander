import math
def codificar(x):
    if not isinstance(x,(float,int)) or isinstance(x,bool):raise ValueError('entrada inválida')
    try:x=float(x)
    except OverflowError:raise ValueError('entrada host inválida') from None
    if not math.isfinite(x):raise ValueError('entrada host inválida')
    s=0x80000000 if math.copysign(1,x)<0 else 0
    m,e=math.frexp(abs(x));exp=e+126
    if not m or exp<1:return s
    if exp>255:return s|0x7fffffff
    return s|(exp<<23)|int((m*2-1)*2**23)
