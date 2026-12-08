from dc.r5900_decode import sequencia
SUP=set('NOP ADDIU ORI ANDI XORI LUI ADDU SUBU AND OR XOR SLL SRL SRA LW SW'.split())
def emitir(dados,base=0):
    seq=sequencia(dados,base)
    if any(i['op'] not in SUP for i in seq):raise ValueError('instrução fora do subconjunto LOW32')
    c=['#include <stdint.h>','#include <stddef.h>','int bloco(uint32_t r[32], uint8_t *mem, size_t n) {','r[0]=0;']
    for i in seq:
        op=i['op'];rs,rt,rd,sa,imm=(i[k] for k in ('rs','rt','rd','sa','imm'));a=f'r[{rs}]';b=f'r[{rt}]';k=rt;expr=None
        if op=='NOP':continue
        if op in ('ADDIU','ORI','ANDI','XORI'):
            s={'ADDIU':'+','ORI':'|','ANDI':'&','XORI':'^'}[op];expr=f'{a} {s} UINT32_C({imm&0xffffffff})'
        elif op=='LUI':expr=f'UINT32_C({(imm&65535)<<16})'
        elif op in ('ADDU','SUBU','AND','OR','XOR'):
            k=rd;s={'ADDU':'+','SUBU':'-','AND':'&','OR':'|','XOR':'^'}[op];expr=f'{a} {s} {b}'
        elif op in ('SLL','SRL','SRA'):
            k=rd;expr=f'{b} {"<<" if op=="SLL" else ">>"} {sa}'
            if op=='SRA' and sa:expr=f'({expr}) | (({b} & UINT32_C(2147483648)) ? (UINT32_MAX << {32-sa}) : 0u)'
        else:
            c+=['{',f'uint32_t addr = {a} + UINT32_C({imm&0xffffffff});','if ((addr & 3u) || addr > n || n - addr < 4) return -1;']
            if op=='LW':
                if rt:c.append(f'{b} = '+ ' | '.join(f'((uint32_t)mem[addr+{j}] << {8*j})' for j in range(4))+';')
            else:c.extend(f'mem[addr+{j}] = (uint8_t)({b} >> {8*j});' for j in range(4))
            c.append('}');continue
        if k:c.append(f'r[{k}] = {expr};')
    return '\n'.join(c+['return 0;','}'])+'\n'
