import struct

def _565(p):return ((p[0]*31+127)//255<<11)|((p[1]*63+127)//255<<5)|((p[2]*31+127)//255)
def _rgb(v):
    r,g,b=v>>11,(v>>5)&63,v&31;return ((r<<3)|(r>>2),(g<<2)|(g>>4),(b<<3)|(b>>2))
def bloco(rgba):
    if not isinstance(rgba,bytes) or len(rgba)!=64 or min(rgba[3::4])<128:raise ValueError('BC1 opaco exige 16 pixels')
    p=[rgba[i:i+3] for i in range(0,64,4)];v=[_565(x) for x in p];a,b=max(v),min(v)
    if a==b:
        if a<65535:a+=1
        else:b-=1
    x,y=_rgb(a),_rgb(b);pal=[x,y,tuple((2*i+j)//3 for i,j in zip(x,y)),tuple((i+2*j)//3 for i,j in zip(x,y))];k=0
    for i,q in enumerate(p):k|=min(range(4),key=lambda j:sum((u-v)**2 for u,v in zip(q,pal[j])))<<(2*i)
    return struct.pack('<HHI',a,b,k)
def imagem(rgba,w,h):
    if type(w) is not int or type(h) is not int or min(w,h)<1 or not isinstance(rgba,bytes) or len(rgba)!=w*h*4 or len(rgba)>16*1024*1024:raise ValueError('imagem inválida')
    o=bytearray()
    for y in range(0,h,4):
        for x in range(0,w,4):
            b=bytearray()
            for yy in range(4):
                for xx in range(4):
                    p=(min(y+yy,h-1)*w+min(x+xx,w-1))*4;b.extend(rgba[p:p+4])
            o.extend(bloco(bytes(b)))
    return bytes(o)
