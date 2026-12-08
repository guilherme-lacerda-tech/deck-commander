from pathlib import Path
import os
import struct

LIMIT = 32 * 1024 * 1024

def _read(f, offset, size, total):
    if offset < 0 or size < 0 or offset + size > total or size > LIMIT:
        raise ValueError("Intervalo inválido")
    f.seek(offset)
    data = f.read(size)
    if len(data) != size:
        raise ValueError("Arquivo truncado")
    return data

def _total(f):
    return os.fstat(f.fileno()).st_size

import zlib

def _rgb(v):
    r=(v>>11)&31; g=(v>>5)&63; b=v&31
    return ((r<<3)|(r>>2),(g<<2)|(g>>4),(b<<3)|(b>>2),255)

def _colors(block,bc3):
    a,b,bits=struct.unpack('<HHI',block); p,q=_rgb(a),_rgb(b)
    if a>b or bc3:
        colors=[p,q,tuple((2*x+y)//3 for x,y in zip(p,q)),tuple((x+2*y)//3 for x,y in zip(p,q))]
    else:
        colors=[p,q,tuple((x+y)//2 for x,y in zip(p,q)),(0,0,0,0)]
    return [colors[(bits>>(2*i))&3] for i in range(16)]

def _chunk(tag,data):
    return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data)&0xffffffff)

def converter(caminho,destino):
    with open(caminho,'rb') as f:
        total=_total(f); h=_read(f,0,128,total)
        height,width=struct.unpack_from('<II',h,12); cc=h[84:88]
        if h[:4]!=b'DDS ' or struct.unpack_from('<I',h,4)[0]!=124 or struct.unpack_from('<I',h,76)[0]!=32 or struct.unpack_from('<I',h,112)[0] or cc not in (b'DXT1',b'DXT5') or not 1<=width<=512 or not 1<=height<=512:
            raise ValueError("DDS não suportado")
        bc3=cc==b'DXT5'; stride=16 if bc3 else 8
        nx=(width+3)//4; ny=(height+3)//4
        data=_read(f,128,nx*ny*stride,total)
    pixels=bytearray(width*height*4)
    for y in range(ny):
        for x in range(nx):
            i=(y*nx+x)*stride; block=data[i:i+stride]
            colors=_colors(block[-8:],bc3)
            if bc3:
                a,b=block[:2]; idx=int.from_bytes(block[2:8],'little')
                alpha=[a,b]+([( (7-k)*a+k*b)//7 for k in range(1,7)] if a>b else [((5-k)*a+k*b)//5 for k in range(1,5)]+[0,255])
                colors=[c[:3]+(alpha[(idx>>(3*j))&7],) for j,c in enumerate(colors)]
            for j,c in enumerate(colors):
                px=x*4+j%4; py=y*4+j//4
                if px<width and py<height:
                    pos=(py*width+px)*4; pixels[pos:pos+4]=bytes(c)
    raw=b''.join(b'\0'+pixels[y*width*4:(y+1)*width*4] for y in range(height))
    png=b'\x89PNG\r\n\x1a\n'+_chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,6,0,0,0))+_chunk(b'IDAT',zlib.compress(raw))+_chunk(b'IEND',b'')
    created=False
    try:
        with open(destino,'xb') as out:
            created=True; out.write(png)
    except BaseException:
        if created: Path(destino).unlink(missing_ok=True)
        raise
    return dict(largura=width,altura=height,formato='BC3' if bc3 else 'BC1')
