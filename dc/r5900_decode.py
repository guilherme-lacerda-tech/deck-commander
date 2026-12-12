import struct
R={0:'SLL',2:'SRL',3:'SRA',8:'JR',9:'JALR',33:'ADDU',35:'SUBU',36:'AND',37:'OR',38:'XOR',42:'SLT'}
I={2:'J',3:'JAL',4:'BEQ',5:'BNE',9:'ADDIU',12:'ANDI',13:'ORI',14:'XORI',15:'LUI',32:'LB',33:'LH',35:'LW',36:'LBU',37:'LHU',40:'SB',41:'SH',43:'SW',55:'LD',63:'SD'}
def decodificar(palavra,pc=0):
    if type(palavra) is not int or not 0<=palavra<=0xffffffff or type(pc) is not int or not 0<=pc<=0xffffffff:raise ValueError('palavra/pc inválido')
    w=palavra;op='NOP' if w==0 else R.get(w&63,'UNKNOWN') if w>>26==0 else I.get(w>>26,'UNKNOWN');imm=w&65535
    if op not in ('ANDI','ORI','XORI','LUI') and imm>=32768:imm-=65536
    alvo=None
    if op in ('BEQ','BNE'):alvo=(pc+4+imm*4)&0xffffffff
    elif op in ('J','JAL'):alvo=((pc+4)&0xf0000000)|((w&0x3ffffff)<<2)
    return dict(op=op,pc=pc,rs=(w>>21)&31,rt=(w>>16)&31,rd=(w>>11)&31,sa=(w>>6)&31,imm=imm,alvo=alvo)
def sequencia(dados,base=0):
    if not isinstance(dados,bytes) or len(dados)%4 or len(dados)>16*1024*1024 or type(base) is not int or not 0<=base<=0xffffffff:raise ValueError('bloco inválido')
    return [decodificar(w,(base+i*4)&0xffffffff) for i,(w,) in enumerate(struct.iter_unpack('<I',dados))]
