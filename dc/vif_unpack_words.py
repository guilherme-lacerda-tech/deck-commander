import re,struct

def unpack(dados,formato,num,unsigned=False):
    m=re.fullmatch(r'V([234])-(32|16|8)',formato) if isinstance(formato,str) else None
    if not m or type(num) is not int or not 1<=num<=256 or type(unsigned) is not bool or not isinstance(dados,bytes):raise ValueError('formato inválido')
    c,b=map(int,m.groups());size=c*num*b//8
    if len(dados) not in (size,(size+3)//4*4):raise ValueError('tamanho inválido')
    fmt={8:'b',16:'h',32:'i'}[b];fmt=fmt.upper() if unsigned else fmt
    return [[x&0xffffffff for x in row]+[None]*(4-c) for row in struct.iter_unpack('<'+fmt*c,dados[:size])]
