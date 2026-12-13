import struct
import os
from pathlib import Path

def niveis(rgba, w, h):
    if type(w) is not int or type(h) is not int or min(w, h) < 1 or not isinstance(rgba, bytes) or len(rgba) != 4 * w * h or len(rgba) > 16 * 1024 * 1024:
        raise ValueError('imagem inválida')
    r = [(w, h, rgba)]
    while w > 1 or h > 1:
        nw, nh = max(1, w // 2), max(1, h // 2)
        o = bytearray()
        for y in range(nh):
            y0, y1 = y * h // nh, (y + 1) * h // nh
            for x in range(nw):
                x0, x1 = x * w // nw, (x + 1) * w // nw
                n = (y1 - y0) * (x1 - x0)
                s = [0] * 4
                for yy in range(y0, y1):
                    for xx in range(x0, x1):
                        p = (yy * w + xx) * 4
                        for k in range(4):
                            s[k] += rgba[p + k]
                o.extend((2 * v + n) // (2 * n) for v in s)
        w, h, rgba = nw, nh, bytes(o)
        r.append((w, h, rgba))
    return r

def _565(p):
    return ((p[0] * 31 + 127) // 255 << 11) | ((p[1] * 63 + 127) // 255 << 5) | ((p[2] * 31 + 127) // 255)

def _rgb_bc1(v):
    r, g, b = v >> 11, (v >> 5) & 63, v & 31
    return ((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2))

def _encode_color_block(pixels):
    p = [pixels[i:i+3] for i in range(0, 48, 4)]
    v = [_565(x) for x in p]
    a, b = max(v), min(v)
    if a == b:
        if a < 65535:
            a += 1
        else:
            b -= 1
    x, y = _rgb_bc1(a), _rgb_bc1(b)
    pal = [x, y, tuple((2 * i + j) // 3 for i, j in zip(x, y)), tuple((i + 2 * j) // 3 for i, j in zip(x, y))]
    k = 0
    for i, q in enumerate(p):
        k |= min(range(4), key=lambda j: sum((u - v) ** 2 for u, v in zip(q, pal[j]))) << (2 * i)
    return struct.pack('<HHI', a, b, k)

def bloco_bc1(rgba):
    if not isinstance(rgba, bytes) or len(rgba) != 64 or min(rgba[3::4]) < 128:
        raise ValueError('BC1 opaco exige 16 pixels')
    return _encode_color_block(rgba)

def bloco_bc3(rgba):
    if not isinstance(rgba, bytes) or len(rgba) != 64:
        raise ValueError('BC3 exige 16 pixels')
    alphas = rgba[3::4]
    alpha_0, alpha_1 = alphas[0], alphas[8]
    mask = 0
    if alpha_0 == alpha_1:
        pass
    elif alpha_0 > alpha_1:
        for i, a in enumerate(alphas):
            idx = ((7 - i) * alpha_0 + i * alpha_1 + 3) // 7 if alpha_0 != alpha_1 else 0
            idx = min(7, max(0, round((a - alpha_1) * 7 / (alpha_0 - alpha_1)))) if alpha_0 != alpha_1 else 0
            mask |= (idx & 7) << (3 * i)
    else:
        for i, a in enumerate(alphas):
            if a >= alpha_0 and a <= alpha_1:
                idx = round((a - alpha_0) * 5 / (alpha_1 - alpha_0)) + 1 if alpha_1 != alpha_0 else 0
                idx = min(5, max(1, idx))
            elif a < alpha_0:
                idx = 0
            else:
                idx = 6
            mask |= (idx & 7) << (3 * i)
    color_data = _encode_color_block(rgba)
    return bytes([alpha_0, alpha_1]) + mask.to_bytes(6, 'little') + color_data

def imagem_bc1(rgba, w, h):
    if type(w) is not int or type(h) is not int or min(w, h) < 1 or not isinstance(rgba, bytes) or len(rgba) != w * h * 4 or len(rgba) > 16 * 1024 * 1024:
        raise ValueError('imagem inválida')
    o = bytearray()
    for y in range(0, h, 4):
        for x in range(0, w, 4):
            b = bytearray()
            for yy in range(4):
                for xx in range(4):
                    p = (min(y + yy, h - 1) * w + min(x + xx, w - 1)) * 4
                    b.extend(rgba[p:p + 4])
            o.extend(bloco_bc1(bytes(b)))
    return bytes(o)

def imagem_bc3(rgba, w, h):
    if type(w) is not int or type(h) is not int or min(w, h) < 1 or not isinstance(rgba, bytes) or len(rgba) != w * h * 4 or len(rgba) > 16 * 1024 * 1024:
        raise ValueError('imagem inválida')
    o = bytearray()
    for y in range(0, h, 4):
        for x in range(0, w, 4):
            b = bytearray()
            for yy in range(4):
                for xx in range(4):
                    p = (min(y + yy, h - 1) * w + min(x + xx, w - 1)) * 4
                    b.extend(rgba[p:p + 4])
            o.extend(bloco_bc3(bytes(b)))
    return bytes(o)

def gravar(rgba, w, h, formato, destino):
    if w > 512 or h > 512:
        raise ValueError('w,h<=512 para compatibilidade M02')
    if formato not in ('BC1', 'BC3'):
        raise ValueError('formato inválido')
    if formato == 'BC1':
        encoder = imagem_bc1
        cc = b'DXT1'
        stride = 8
    else:
        encoder = imagem_bc3
        cc = b'DXT5'
        stride = 16

    levels = niveis(rgba, w, h)
    mips = len(levels)
    data = b''.join(encoder(level[2], level[0], level[1]) for level in levels)

    level0_blocks = ((w + 3) // 4) * ((h + 3) // 4)
    linear_size = level0_blocks * stride

    flags = 0xA1007
    caps1 = 0x1000 | 0x8
    if mips > 1:
        caps1 |= 0x400000

    header = bytearray(128)
    header[0:4] = b'DDS '
    header[4:8] = struct.pack('<I', 124)
    header[8:12] = struct.pack('<I', flags)
    header[12:16] = struct.pack('<I', h)
    header[16:20] = struct.pack('<I', w)
    header[20:24] = struct.pack('<I', linear_size)
    header[24:28] = struct.pack('<I', 0)
    header[28:32] = struct.pack('<I', mips)
    header[32:76] = b'\x00' * 44
    header[76:80] = struct.pack('<I', 32)
    header[80:84] = struct.pack('<I', 4)
    header[84:88] = cc
    header[88:108] = b'\x00' * 20
    header[108:112] = struct.pack('<I', caps1)
    header[112:116] = struct.pack('<I', 0)
    header[116:120] = struct.pack('<I', 0)
    header[120:124] = struct.pack('<I', 0)
    header[124:128] = struct.pack('<I', 0)

    try:
        with open(destino, 'xb') as f:
            f.write(header)
            f.write(data)
    except FileExistsError:
        raise

    return {
        'largura': w,
        'altura': h,
        'formato': formato,
        'mips': mips,
        'bytes': 128 + len(data)
    }
