"""Média RGBA8 linear; sem conversão sRGB ou alpha premultiplicado."""
def niveis(rgba,w,h):
    if type(w) is not int or type(h) is not int or min(w,h)<1 or not isinstance(rgba,bytes) or len(rgba)!=4*w*h or len(rgba)>16*1024*1024:raise ValueError('imagem inválida')
    r=[(w,h,rgba)]
    while w>1 or h>1:
        nw,nh=max(1,w//2),max(1,h//2);o=bytearray()
        for y in range(nh):
            y0,y1=y*h//nh,(y+1)*h//nh
            for x in range(nw):
                x0,x1=x*w//nw,(x+1)*w//nw;n=(y1-y0)*(x1-x0);s=[0]*4
                for yy in range(y0,y1):
                    for xx in range(x0,x1):
                        p=(yy*w+xx)*4
                        for k in range(4):s[k]+=rgba[p+k]
                o.extend((2*v+n)//(2*n) for v in s)
        w,h,rgba=nw,nh,bytes(o);r.append((w,h,rgba))
    return r
