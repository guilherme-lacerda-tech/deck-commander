from dc.ee_dma_tag import decodificar
def planejar(mem,tadr,limite=1024):
    if not isinstance(mem,bytes) or type(tadr)is not int or tadr<0 or tadr%16 or type(limite)is not int or not 1<=limite<=100000:raise ValueError('DMA inválido')
    pc=tadr;stack=[];seen=set();out=[]
    for _ in range(limite):
        key=(pc,tuple(stack))
        if key in seen or pc%16 or pc<0 or pc+16>len(mem):raise ValueError('ciclo/tag inválido')
        seen.add(key);t=decodificar(mem[pc:pc+16]);i=t['id'];n=t['qwc']*16;a=t['addr']
        if t['irq'] or t['spr'] or i==4:raise ValueError('DMA fora do escopo')
        o=a if i in (0,3) else pc+16
        if o>len(mem) or n>len(mem)-o:raise ValueError('payload truncado')
        out.append(dict(tag=pc,offset=o,tamanho=n))
        if i in (0,7) or i==6 and not stack:return out
        if i==1:pc=o+n
        elif i==2:pc=a
        elif i==3:pc+=16
        elif i==5:
            if len(stack)>=2:raise ValueError('stack cheia')
            stack.append(o+n);pc=a
        elif i==6:pc=stack.pop()
    raise ValueError('limite DMA')
