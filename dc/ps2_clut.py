def paleta(dados,csm):
    if not isinstance(dados,bytes) or not (csm==1 and len(dados)==1024 or csm==2 and len(dados) in (64,1024)):raise ValueError('paleta não suportada')
    p=[tuple(dados[i:i+4]) for i in range(0,len(dados),4)]
    return [p[(i&~24)|((i&8)<<1)|((i&16)>>1)] for i in range(256)] if csm==1 else p
def aplicar(indices,cores):
    if not isinstance(indices,bytes) or len(indices)>4*1024*1024 or not isinstance(cores,list) or len(cores) not in (16,256) or any(not isinstance(c,(tuple,list)) or len(c)!=4 or any(type(x) is not int or not 0<=x<=255 for x in c) for c in cores):raise ValueError('índices/paleta inválidos')
    if any(i>=len(cores) for i in indices):raise ValueError('índice inválido')
    return b''.join(bytes(cores[i]) for i in indices)
