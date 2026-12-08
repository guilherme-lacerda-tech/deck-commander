def operar(op,a,b):
    if op not in ('PADDB','PADDH','PADDW','PSUBB','PSUBH','PSUBW') or any(type(x) is not int or not 0<=x<2**128 for x in (a,b)):raise ValueError('op/u128 inválido')
    n={'B':8,'H':16,'W':32}[op[-1]];mask=(1<<n)-1;r=0
    for i in range(0,128,n):
        x=(a>>i)&mask;y=(b>>i)&mask;r|=(((x+y if op.startswith('PADD') else x-y)&mask)<<i)
    return r
