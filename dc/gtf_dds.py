"""Standard PS3 GTF -> DDS (2D, identity remap, DXT1/3/5 or ARGB8).
No proprietary SDK. Explicit layout choices for ambiguous linear mip pitch.
No automatic overwrite; source is read-only. No color correction/upscale.
"""
import os,struct
from pathlib import Path
FORMATS={0x85:('ARGB8',4),0x86:('DXT1',8),0x87:('DXT3',16),0x88:('DXT5',16),0x9e:('D8R8G8B8',4)}
# remap aceito por formato: identidade; D8R8G8B8 (intros do GoW III) vem com 0xA9E4 = alfa ONE, demais canais identidade.
REMAPS={0x85:(0xaae4,),0x86:(0xaae4,),0x87:(0xaae4,),0x88:(0xaae4,),0x9e:(0xa9e4,)}
RGB32=(0x85,0x9e)
VERSIONS={0x020101ff,0x020200ff}
MAX_BYTES=128*1024*1024

def ler(path):
    with open(path,'rb') as f:
        total=os.fstat(f.fileno()).st_size;h=f.read(12)
        if len(h)!=12:raise ValueError('GTF truncado')
        ver,declared,count=struct.unpack('>III',h)
        if ver not in VERSIONS or not 1<=count<=1024 or declared>total:raise ValueError('GTF inválido/versão não suportada')
        table_end=12+count*36;raw=f.read(count*36)
        if len(raw)!=count*36:raise ValueError('tabela GTF truncada')
    out=[];ids=set();ranges=[]
    for i in range(count):
        p=i*36;ident,offset,size,fmt,mips,dim,cube,remap,w,h,depth,loc,pad,pitch,rsx=struct.unpack_from('>IIIBBBBIHHHBBII',raw,p)
        if ident in ids or not table_end<=offset<=total or not 0<size<=total-offset or not 1<=w<=16384 or not 1<=h<=16384 or not 1<=mips<=max(w,h).bit_length():raise ValueError('atributo GTF inválido')
        ids.add(ident);ranges.append((offset,offset+size));base=fmt&~0x20
        out.append({'id':ident,'offset':offset,'tamanho':size,'formato':FORMATS.get(base,('desconhecido',0))[0],'base':base,'linear':bool(fmt&0x20),'mips':mips,'dimensao':dim,'cubemap':cube,'remap':remap,'largura':w,'altura':h,'profundidade':depth,'localizacao':loc,'pitch':pitch,'rsx_offset':rsx})
    ranges.sort()
    if any(a[1]>b[0] for a,b in zip(ranges,ranges[1:])):raise ValueError('texturas sobrepostas')
    return {'versao':ver,'bytes_declarados':declared,'texturas':out}

def _grid(w,h,fmt):return (w,h,4) if fmt in RGB32 else ((w+3)//4,(h+3)//4,FORMATS[fmt][1])
def _pot(v):return v>0 and not v&(v-1)

def morton(x,y,w,h):
    # Rectangular power-of-two Morton order; consume bits only for existing axes.
    if not _pot(w) or not _pot(h) or not 0<=x<w or not 0<=y<h:raise ValueError('grade Morton inválida')
    result=0;shift=0
    for bit in range(max(w,h).bit_length()-1):
        if 1<<bit<w:result|=((x>>bit)&1)<<shift;shift+=1
        if 1<<bit<h:result|=((y>>bit)&1)<<shift;shift+=1
    return result

def _deswizzle(raw,w,h,n):
    if not _pot(w) or not _pot(h):raise ValueError('swizzle NPOT não comprovado')
    out=bytearray(len(raw));xs=[morton(x,0,w,h) for x in range(w)];ys=[morton(0,y,w,h) for y in range(h)]
    for y,ycode in enumerate(ys):
        for x,xcode in enumerate(xs):
            s=(xcode|ycode)*n;d=(y*w+x)*n;out[d:d+n]=raw[s:s+n]
    return bytes(out)

def _dds(w,h,mips,base):
    x,y,n=_grid(w,h,base);compressed=base not in RGB32
    flags=0x1007|(0x80000 if compressed else 8)|(0x20000 if mips>1 else 0)
    pf=[32,4,int.from_bytes(FORMATS[base][0].encode(),'little'),0,0,0,0,0] if compressed else [32,0x41,0,32,0xff0000,0xff00,0xff,0xff000000]
    caps=0x1000|(0x400008 if mips>1 else 0)
    return b'DDS '+struct.pack('<31I',124,flags,h,w,x*y*n if compressed else x*n,0,mips,*([0]*11),*pf,caps,0,0,0,0)

def converter(path,destino,*,texture_id=None,linear_mips='auto',argb_ordem='ARGB',bc_layout='morton',max_bytes=MAX_BYTES):
    """Convert one texture. ARGB is big-endian word bytes; RGBA is explicit variant.
    For DXT, Morton mode uses block grid; 'linear' for independently verified
    contiguous compressed layout. No guessing when pitch/mip layout ambiguous.
    """
    if not 1<=max_bytes<=MAX_BYTES or linear_mips not in ('auto','tight','fixed') or argb_ordem not in ('ARGB','RGBA') or bc_layout not in ('morton','linear'):raise ValueError('opções inválidas')
    textures=ler(path)['texturas']
    if texture_id is None:
        if len(textures)!=1:raise ValueError('selecione texture_id')
        t=textures[0]
    else:
        t=next((v for v in textures if v['id']==texture_id),None)
        if t is None:raise ValueError('textura ausente')
    base=t['base'];w=t['largura'];h=t['altura'];m=t['mips']
    if base not in FORMATS or t['dimensao']!=2 or t['cubemap'] or t['profundidade'] not in (0,1) or t['remap'] not in REMAPS[base]:raise ValueError('formato/dimensão/remap não suportado')
    if t['tamanho']>max_bytes:raise ValueError('textura excede limite')
    grids=[_grid(max(1,w>>i),max(1,h>>i),base) for i in range(m)]
    rows=[x*n for x,y,n in grids];pitch=t['pitch'];tight=sum(r*y for r,(_,y,_) in zip(rows,grids))
    if tight>max_bytes:raise ValueError('DDS excede limite')
    if t['linear']:
        if pitch<rows[0]:raise ValueError('pitch inválido')
        layouts={}
        # tight includes row padding on first level only if pitch == row width.
        if pitch==rows[0] and tight==t['tamanho']:layouts['tight']=rows
        fixed=sum(pitch*y for _,y,_ in grids)
        if fixed==t['tamanho']:layouts['fixed']=[pitch]*m
        if linear_mips!='auto':
            if linear_mips not in layouts:raise ValueError('pitch/mips não correspondem ao tamanho')
            pitches=layouts[linear_mips]
        elif not layouts:raise ValueError('layout linear não comprovado pelo tamanho')
        elif len({tuple(p) for p in layouts.values()})!=1:raise ValueError('layout linear ambíguo')
        else:pitches=next(iter(layouts.values()))
    else:
        if pitch!=0 or tight!=t['tamanho']:raise ValueError('layout swizzle não comprovado')
        pitches=rows
    created=False;dest=Path(destino)
    try:
        with open(path,'rb') as f,dest.open('xb') as out:
            created=True;f.seek(t['offset']);out.write(_dds(w,h,m,base))
            for (x,y,n),stride,row in zip(grids,pitches,rows):
                raw=f.read(stride*y)
                if len(raw)!=stride*y:raise ValueError('textura truncada')
                if t['linear']:raw=b''.join(raw[i*stride:i*stride+row] for i in range(y))
                elif base in RGB32 or bc_layout=='morton':raw=_deswizzle(raw,x,y,n)
                if base in RGB32:
                    b=bytearray(len(raw))
                    if argb_ordem=='ARGB':
                        b[0::4]=raw[3::4];b[1::4]=raw[2::4];b[2::4]=raw[1::4];b[3::4]=raw[0::4]
                    else:
                        b[0::4]=raw[2::4];b[1::4]=raw[1::4];b[2::4]=raw[0::4];b[3::4]=raw[3::4]
                    if base==0x9e:b[3::4]=bytes([255])*(len(b)//4)  # remap A=ONE: o byte D é ignorado pelo RSX
                    raw=b
                out.write(raw)
    except BaseException:
        if created:dest.unlink(missing_ok=True)
        raise
    return dict(t,dds=str(dest),bytes_dds=128+tight,layout_bc=bc_layout,ordem_argb=argb_ordem,validado_visual=False)


def _rgb565(r: int, g: int, b: int) -> int:
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def codificar_rgba_bc3(data: bytes, w: int, h: int) -> bytes:
    """Codifica pixels RGBA em blocos BC3 de 4 por 4 pixels."""
    if w <= 0 or h <= 0 or w % 4 or h % 4 or len(data) != w * h * 4:
        raise ValueError("imagem RGBA deve conter blocos 4x4 completos")

    saida = bytearray()
    for bloco_y in range(0, h, 4):
        for bloco_x in range(0, w, 4):
            pixels = [data[((bloco_y + y) * w + bloco_x + x) * 4:
                          ((bloco_y + y) * w + bloco_x + x + 1) * 4]
                      for y in range(4) for x in range(4)]
            alfas = [pixel[3] for pixel in pixels]
            alfa_0, alfa_1 = max(alfas), min(alfas)
            mascara_alfa = 0
            for indice, alfa in enumerate(alfas):
                codigo = 0 if alfa == alfa_0 else 1 if alfa == alfa_1 else 0
                mascara_alfa |= codigo << (3 * indice)

            cores = [(pixel[0], pixel[1], pixel[2]) for pixel in pixels]
            cor_0 = _rgb565(*max(cores, key=lambda cor: sum(cor)))
            cor_1 = _rgb565(*min(cores, key=lambda cor: sum(cor)))
            saida.extend(bytes((alfa_0, alfa_1)))
            saida.extend(mascara_alfa.to_bytes(6, "little"))
            saida.extend(cor_0.to_bytes(2, "little"))
            saida.extend(cor_1.to_bytes(2, "little"))
            saida.extend(bytes(4))
    return bytes(saida)
