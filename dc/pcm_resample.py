def converter(amostras,origem,destino,canais=1):
    if any(type(x) is not int for x in (origem,destino,canais)) or not 1<=origem<=192000 or not 1<=destino<=192000 or not 1<=canais<=8 or not isinstance(amostras,list) or not amostras or len(amostras)%canais or len(amostras)>2000000 or any(type(x) is not int or not -32768<=x<=32767 for x in amostras):raise ValueError('PCM inválido')
    n=len(amostras)//canais;m=max(1,n*destino//origem)
    if m*canais>2000000:raise ValueError('saída grande')
    out=[]
    for j in range(m):
        i,r=divmod(j*origem,destino);i=min(i,n-1);k=min(i+1,n-1)
        for c in range(canais):out.append(round((amostras[i*canais+c]*(destino-r)+amostras[k*canais+c]*r)/destino))
    return out
