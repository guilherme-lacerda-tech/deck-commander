def planejar(instr,regs):
    try:op=instr['op'];pc=instr['pc'];rs=instr['rs'];rt=instr['rt'];rd=instr['rd'];alvo=instr['alvo']
    except (KeyError,TypeError):raise ValueError('instrução inválida') from None
    link=None
    if type(pc) is not int or not 0<=pc<2**32 or pc%4 or not isinstance(regs,list) or len(regs)!=32 or any(type(x) is not int or not 0<=x<2**128 for x in regs) or any(type(x) is not int or not 0<=x<32 for x in (rs,rt,rd)):raise ValueError('estado inválido')
    prox=(pc+8)&0xffffffff;slot=(pc+4)&0xffffffff
    if op in ('BEQ','BNE'):
        eq=(regs[rs]&0xffffffffffffffff)==(regs[rt]&0xffffffffffffffff)
        if eq==(op=='BEQ'):prox=alvo
    elif op in ('J','JAL'):prox=alvo
    elif op in ('JR','JALR'):prox=regs[rs]&0xffffffff
    else:raise ValueError('op inválida')
    if op=='JAL':link=[31,(pc+8)&0xffffffff]
    if op=='JALR' and rd:link=[rd,(pc+8)&0xffffffff]
    if type(prox) is not int or not 0<=prox<2**32 or prox%4:raise ValueError('alvo inválido')
    return dict(slot=slot,proximo=prox,link=link)
