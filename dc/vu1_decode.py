import struct

def decodificar(dados):
    if not isinstance(dados,bytes) or len(dados)%8 or len(dados)>16384:raise ValueError('microprograma inválido')
    out=[]
    for i,(l,u) in enumerate(struct.iter_unpack('<II',dados)):
        pc=i*8;flags={k:bool(u&(1<<(31-j))) for j,k in enumerate('IEMDT')};op='NOP' if u&0x7ffffff==0x2ff else {0x28:'ADD',0x2a:'MUL',0x2c:'SUB'}.get(u&63,'UNKNOWN');up=dict(op=op,fd=(u>>6)&31,fs=(u>>11)&31,ft=(u>>16)&31,mask=(u>>21)&15)
        imm=alvo=None
        if flags['I']:op='IMMEDIATE'
        elif l==0x8000033c:op='NOP'
        elif l>>25==0x20:op='B';imm=(l&2047)-2048 if l&1024 else l&2047;alvo=pc+8+imm*8
        else:op='UNKNOWN'
        out.append(dict(pc=pc,lower_raw=l,upper_raw=u,flags=flags,upper=up,lower=dict(op=op,imm=imm,alvo=alvo)))
    return out
