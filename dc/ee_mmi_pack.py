def operar(op,rs,rt):
    if any(type(x)is not int or not 0<=x<2**128 for x in (rs,rt)):raise ValueError('u128 inválido')
    m=(1<<64)-1
    if op=='PCPYLD':return ((rs&m)<<64)|(rt&m)
    if op=='PCPYUD':return ((rt>>64)<<64)|(rs>>64)
    if op not in ('PEXTLB','PEXTLH','PEXTLW','PEXTUB','PEXTUH','PEXTUW'):raise ValueError('op inválida')
    w={'B':8,'H':16,'W':32}[op[-1]];n=64//w;start=n if op[4]=='U' else 0;mask=(1<<w)-1;out=0
    for j in range(n):
        for k,v in enumerate((rt,rs)):out|=((v>>((start+j)*w))&mask)<<((2*j+k)*w)
    return out
