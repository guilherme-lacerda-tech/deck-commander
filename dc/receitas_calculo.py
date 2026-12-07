"""Bounded expression adapters; no execution of arbitrary model-supplied Python."""
import ast, operator, random
# input fixtures carry only header slices; outputs are metadata, not verified payload ranges.
TASKS={
 'nes_layout':('iNES legacy (not NES 2.0): byte 4 = PRG count (16 KiB each); byte 5 = CHR count (8 KiB each); byte 6 bit 2 indicates 512-byte trainer following 16-byte header. Return prg_offset, prg_bytes, chr_offset, chr_bytes.', ['prg_offset','prg_bytes','chr_offset','chr_bytes']),
 'gba_checksum':('GBA header checksum: complement is negative sum of bytes 0xA0 through 0xBC inclusive minus 0x19, modulo 256. Return calculated_checksum.', ['calculated_checksum']),
 'nds_arm_layout':('Nintendo DS: ARM9 ROM offset at 0x20, size at 0x2C; ARM7 offset at 0x30, size at 0x3C; all unsigned 32-bit little endian. Return arm9_offset, arm9_end, arm7_offset, arm7_end (exclusive).', ['arm9_offset','arm9_end','arm7_offset','arm7_end']),
 'dds_bc1_layout':('DDS BC1 compressed top mip only: height uint32 little endian at 12, width at 16. Each 4x4 block is 8 bytes, at least one block in each dimension. Return blocks_x, blocks_y, top_mip_bytes.', ['blocks_x','blocks_y','top_mip_bytes']),
 'ktx2_level0':('KTX2 first level index starts at byte 80: byteOffset, byteLength and uncompressedByteLength are consecutive unsigned 64-bit little endian integers. Return offset, length, end (exclusive), uncompressed_length.', ['offset','length','end','uncompressed_length']),
 'glb_chunk0':('GLB version 2: 12-byte file header; first chunk length is unsigned 32-bit little endian at byte 12; chunk header is 8 bytes. Return payload_offset, payload_bytes, payload_end (exclusive).', ['payload_offset','payload_bytes','payload_end']),
 'pvr3_payload':('PVR v3 header length 52; metadata byte count at offset 48 unsigned little-endian 32-bit. Return metadata_offset, metadata_bytes, texture_offset.', ['metadata_offset','metadata_bytes','texture_offset']),
 'xex2_table':('XEX2 fixed header 24 bytes; optional header count is unsigned big-endian 32-bit at byte 20; each optional header entry is 8 bytes. Return table_offset, table_bytes, table_end (exclusive).', ['table_offset','table_bytes','table_end']),
}
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod,ast.BitAnd:operator.and_,ast.BitOr:operator.or_,ast.BitXor:operator.xor}
CMP={ast.Eq:operator.eq,ast.NotEq:operator.ne,ast.Gt:operator.gt,ast.Lt:operator.lt,ast.GtE:operator.ge,ast.LtE:operator.le}

def evaluate(expr,data):
    if not isinstance(expr,str) or len(expr)>400: raise ValueError('expression length')
    tree=ast.parse(expr,mode='eval');
    if sum(1 for _ in ast.walk(tree))>100: raise ValueError('expression too complex')
    def bounded(v):
        if type(v) not in (int,bool) or abs(v)>2**80: raise ValueError('integer bound')
        return v
    def read(o,n,endian):
        if type(o)!=int or o<0 or o+n>len(data): raise ValueError('read bounds')
        return int.from_bytes(data[o:o+n],endian)
    def sum_range(a,b):
        if not 0<=a<=b<=len(data): raise ValueError('sum bounds')
        return sum(data[a:b])
    fns={'byte':lambda o:read(o,1,'little'),'u32le':lambda o:read(o,4,'little'),'u32be':lambda o:read(o,4,'big'),'u64le':lambda o:read(o,8,'little'),'sum_range':sum_range,'max':max,'min':min}
    def ev(n):
        if isinstance(n,ast.Constant) and type(n.value)==int: return bounded(n.value)
        if isinstance(n,ast.BinOp) and type(n.op) in OPS: return bounded(OPS[type(n.op)](ev(n.left),ev(n.right)))
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)): return bounded((-1 if isinstance(n.op,ast.USub) else 1)*ev(n.operand))
        if isinstance(n,ast.Compare) and len(n.ops)==1 and type(n.ops[0]) in CMP: return CMP[type(n.ops[0])](ev(n.left),ev(n.comparators[0]))
        if isinstance(n,ast.IfExp): return ev(n.body if ev(n.test) else n.orelse)
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in fns and not n.keywords and len(n.args)<=4: return bounded(fns[n.func.id](*[ev(a) for a in n.args]))
        raise ValueError('unsupported expression')
    return ev(tree.body)

def apply(task,recipe,data):
    fields=TASKS[task][1]
    if not isinstance(recipe,dict) or set(recipe)!={'id','expressions'} or recipe['id']!=task or not isinstance(recipe['expressions'],dict) or set(recipe['expressions'])!=set(fields): raise ValueError('wrong schema')
    return {k:evaluate(recipe['expressions'][k],data) for k in fields}

def fixtures(task):
    rng=random.Random(18441)
    for i in range(24):
        b=bytearray(rng.randbytes(192)); a=rng.randrange(1,2000); c=rng.randrange(1,3000); d=rng.randrange(1,5000); e=rng.randrange(1,1000)
        def put(o,v,n=4,end='little'): b[o:o+n]=v.to_bytes(n,end)
        if task=='nes_layout':
            a=i%5;c=i%7;b[4]=a;b[5]=c;b[6]=(i%2)*4; p=16+512*(i%2); out=[p,a*16384,p+a*16384,c*8192]
        elif task=='gba_checksum': out=[(-sum(b[160:189])-25)%256]
        elif task=='nds_arm_layout':
            for o,v in [(32,a),(44,c),(48,d),(60,e)]: put(o,v)
            out=[a,a+c,d,d+e]
        elif task=='dds_bc1_layout':
            a=[1,2,3,4,5,7,8,9,256,1023,4096,0][i%12];c=[0,1,3,4,5,8,9,127,256,1024,2049,7][i%12];put(16,a);put(12,c);x=max(1,(a+3)//4);y=max(1,(c+3)//4);out=[x,y,x*y*8]
        elif task=='ktx2_level0':
            a+=2**32 if i%2 else 0;put(80,a,8);put(88,c,8);put(96,d,8);out=[a,c,a+c,d]
        elif task=='glb_chunk0': put(12,a);out=[20,a,20+a]
        elif task=='pvr3_payload': put(48,a);out=[52,a,52+a]
        elif task=='xex2_table': put(20,a,4,'big');out=[24,a*8,24+a*8]
        else: raise ValueError(task)
        yield bytes(b),dict(zip(TASKS[task][1],out))

def oracle(task,recipe):
    for i,(data,expected) in enumerate(fixtures(task)):
        got=apply(task,recipe,data)
        if got!=expected: raise ValueError(f'fixture {i}: expected {expected}; got {got}')
    return 24

def prompt(task,feedback=''):
    description,fields=TASKS[task]
    return f'''Implement a real reusable game asset header calculation. {description}\nReturn only JSON with schema {{"id":"{task}","expressions":{{"FIELD":"EXPRESSION"}}}}. Required keys: {', '.join(fields)}. Each expression is independent and can use integer constants, + - * // % & | ^, comparisons, conditional expressions (a if condition else b), max(), min(), byte(offset), u32le(offset), u32be(offset), u64le(offset), sum_range(start,end_exclusive). Do not use variables or other functions. No Python statements, no imports. {feedback}'''

BASELINES={
'nes_layout':{'prg_offset':'16 + (512 if byte(6)&4 else 0)','prg_bytes':'byte(4)*16384','chr_offset':'16+(512 if byte(6)&4 else 0)+byte(4)*16384','chr_bytes':'byte(5)*8192'},
'gba_checksum':{'calculated_checksum':'(-sum_range(160,189)-25)%256'},
'nds_arm_layout':{'arm9_offset':'u32le(32)','arm9_end':'u32le(32)+u32le(44)','arm7_offset':'u32le(48)','arm7_end':'u32le(48)+u32le(60)'},
'dds_bc1_layout':{'blocks_x':'max(1,(u32le(16)+3)//4)','blocks_y':'max(1,(u32le(12)+3)//4)','top_mip_bytes':'8*max(1,(u32le(16)+3)//4)*max(1,(u32le(12)+3)//4)'},
'ktx2_level0':{'offset':'u64le(80)','length':'u64le(88)','end':'u64le(80)+u64le(88)','uncompressed_length':'u64le(96)'},
'glb_chunk0':{'payload_offset':'20','payload_bytes':'u32le(12)','payload_end':'20+u32le(12)'},
'pvr3_payload':{'metadata_offset':'52','metadata_bytes':'u32le(48)','texture_offset':'52+u32le(48)'},
'xex2_table':{'table_offset':'24','table_bytes':'u32be(20)*8','table_end':'24+u32be(20)*8'},
}
