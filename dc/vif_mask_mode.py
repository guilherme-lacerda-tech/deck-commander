def aplicar(vetores,destino,row,col,mask,mode=0):
    def u(x):return type(x)is int and 0<=x<2**32
    def vec(v,none=False):return isinstance(v,(list,tuple)) and len(v)==4 and all(u(x) or (none and x is None) for x in v)
    if not isinstance(vetores,list) or not isinstance(destino,list) or len(vetores)>len(destino) or len(destino)>1048576 or not all(vec(v,True) for v in vetores) or not all(vec(v) for v in destino) or not vec(row) or not vec(col) or not u(mask) or type(mode)is not int or mode not in (0,1,2):raise ValueError('VIF inválido')
    d=[list(x) for x in destino];r=list(row)
    for i,v in enumerate(vetores):
        for j,x in enumerate(v):
            sel=(mask>>(8*(i%4)+2*j))&3
            if sel==0:
                if x is None:raise ValueError('lane ausente')
                y=(x+r[j])&0xffffffff if mode else x;d[i][j]=y
                if mode==2:r[j]=y
            elif sel==1:d[i][j]=r[j]
            elif sel==2:d[i][j]=col[i%4]
    return dict(destino=d,row=r)
