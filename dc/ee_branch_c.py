def emitir(instr,slot):
    def check(i):
        if not isinstance(i,dict):raise ValueError('instrução inválida')
        for k in ('rs','rt','rd'):
            if type(i.get(k))is not int or not 0<=i[k]<32:raise ValueError('registro inválido')
        if type(i.get('pc'))is not int or not 0<=i['pc']<2**32 or i['pc']%4:raise ValueError('pc inválido')
    check(instr);check(slot);i=instr;s=slot;p=i['pc'];op=i.get('op');rs,rt,rd=(i[k] for k in ('rs','rt','rd'))
    if s['pc']!=(p+4)&0xffffffff or s.get('op') not in ('NOP','ADDIU','ADDU'):raise ValueError('slot inválido')
    def r(n):return f'r[{n}]' if n else 'UINT64_C(0)'
    nxt=(p+8)&0xffffffff;a=i.get('alvo');c=['{']
    if op in ('BEQ','BNE','J','JAL'):
        if type(a)is not int or not 0<=a<2**32 or a%4:raise ValueError('alvo inválido')
        expr=f'({r(rs)} {"==" if op=="BEQ" else "!="} {r(rt)} ? UINT32_C({a}) : UINT32_C({nxt}))' if op in ('BEQ','BNE') else f'UINT32_C({a})'
    elif op in ('JR','JALR'):expr=f'(uint32_t){r(rs)}'
    else:raise ValueError('branch inválido')
    c.append(f'uint32_t destino = {expr};')
    link=31 if op=='JAL' else rd if op=='JALR' else 0
    if link:c.append(f'r[{link}]=(uint64_t)(int64_t)(int32_t)UINT32_C({nxt});')
    if s['op']!='NOP':
        a,b,d=(s[k] for k in ('rs','rt','rd'))
        if s['op']=='ADDIU':
            imm=s.get('imm');d=b
            if type(imm)is not int or not -32768<=imm<=32767:raise ValueError('imm inválido')
            expr=f'(uint32_t){r(a)} + UINT32_C({imm&0xffffffff})'
        else:expr=f'(uint32_t){r(a)} + (uint32_t){r(b)}'
        if d:c.append(f'r[{d}]=(uint64_t)(int64_t)(int32_t)({expr});')
    return '\n'.join(c+['next_pc=destino;','}'])
