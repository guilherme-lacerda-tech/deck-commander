import mmap
import os
import struct
import sys
from textim2 import content_key, mix64, fnv, swizzle_256, write_png

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--saida', required=True)
    parser.add_argument('--pal-linear', action='store_true')
    parser.add_argument('--limite', type=int, default=None)
    parser.add_argument('files', nargs='+')
    args = parser.parse_args()

    os.makedirs(args.saida, exist_ok=True)

    # Carregar chaves já processadas
    keys_seen = set()
    index_file = os.path.join(args.saida, 'textures_index.tsv')
    if os.path.exists(index_file):
        with open(index_file, 'r') as f:
            for line in f:
                if line.startswith('#'):
                    continue
                parts = line.strip().split('\t')
                if len(parts) >= 1:
                    try:
                        key = int(parts[0], 16)
                        keys_seen.add(key)
                    except ValueError:
                        pass

    total_nto2 = 0
    valid_count = 0
    new_count = 0

    for filename in args.files:
        with open(filename, 'rb') as f:
            with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
                p = 0
                while True:
                    p = mm.find(b"NTO2", p)
                    if p == -1:
                        break
                    total_nto2 += 1

                    # Ler cabeçalho
                    try:
                        pixpos = struct.unpack('<I', mm[p+20:p+24])[0]
                        palpos = struct.unpack('<I', mm[p+24:p+28])[0]
                        kind = mm[p+28]
                        mips = mm[p+29] >> 4
                        wh = mm[p+30]
                        swz = mm[p+31]
                    except Exception:
                        p += 1
                        continue

                    w = 1 << (wh >> 4)
                    h = 1 << (wh & 15)

                    # Verificar condições válidas
                    if not (
                        kind in (0x00, 0x13, 0x14) and
                        8 <= w <= 1024 and 8 <= h <= 1024 and
                        swz in (0, 1, 3) and
                        mips >= 1 and
                        p + pixpos + (w * h if kind == 0x13 else w * h // 2 if kind == 0x14 else w * h * 4) <= len(mm) and
                        p + palpos + (256 * 4 if kind == 0x13 else 16 * 4) <= len(mm)
                    ):
                        p += 1
                        continue

                    valid_count += 1

                    # Processar dados de pixels
                    idx = [0] * (w * h)
                    base = b''

                    if kind == 0x13:  # 8-bit
                        src = mm[p + pixpos:p + pixpos + w * h]
                        if swz == 0:
                            idx = list(src)
                            base = bytes(src)
                        else:
                            for y in range(h):
                                for x in range(w):
                                    block_location = (y & ~0xf) * w + (x & ~0xf) * 2
                                    swap_selector = (((y+2)>>2)&1)*4
                                    posY = (((y & ~3)>>1) + (y&1)) & 7
                                    column_location = posY*w*2 + ((x+swap_selector)&7)*4
                                    byte_num = ((y>>1)&1) + ((x>>2)&2)
                                    idx[y*w+x] = src[block_location+column_location+byte_num]
                            base = bytes(idx)

                    elif kind == 0x14:  # 4-bit
                        src = mm[p + pixpos:p + pixpos + w * h // 2]
                        if swz == 0:
                            for k in range(w * h // 2):
                                idx[2*k] = src[k] & 15
                                idx[2*k+1] = src[k] >> 4
                            base = bytes(src)
                        else:
                            pages_horz = (w + 127) // 128
                            pages_vert = (h + 127) // 128
                            for y in range(h):
                                for x in range(w):
                                    pageX = x & ~0x7f
                                    pageY = y & ~0x7f
                                    page_number = (pageY//128)*pages_horz + (pageX//128)
                                    page32Y = (page_number // pages_vert) * 32
                                    page32X = (page_number % pages_vert) * 64
                                    page_location = page32Y*h*2 + page32X*4
                                    locX = x & 0x7f
                                    locY = y & 0x7f
                                    block_location = ((locX & ~0x1f)>>1)*h + (locY & ~0xf)*2
                                    swap_selector = (((y+2)>>2)&1)*4
                                    posY = (((y & ~3)>>1) + (y&1)) & 7
                                    column_location = posY*h*2 + ((x+swap_selector)&7)*4
                                    byte_num = (x>>3)&3
                                    bits_set = (y>>1)&1
                                    try:
                                        v = src[page_location+block_location+column_location+byte_num]
                                    except IndexError:
                                        v = 0
                                    idx[y*w+x] = (v >> (bits_set*4)) & 15
                            base = bytes((idx[2*k]&15) | ((idx[2*k+1]&15)<<4) for k in range(w * h // 2))

                    elif kind == 0x00:  # 32-bit
                        raw = mm[p + pixpos:p + pixpos + w * h * 4]
                        base = raw

                    # Processar paleta
                    pal_data = mm[p + palpos:p + palpos + (256 if kind == 0x13 else 16) * 4]
                    pal = []
                    for i in range(0, len(pal_data), 4):
                        c = struct.unpack('<I', pal_data[i:i+4])[0]
                        if not args.pal_linear and kind == 0x13:
                            pal.append(c)
                        else:
                            pal.append(c)

                    # Reordenar paleta se necessário
                    if not args.pal_linear and kind == 0x13:
                        pal = [pal[swizzle_256(i)] for i in range(256)]

                    # Calcular chave
                    key = mix64(content_key(base), fnv(pal, 0xFFFFFFFF))
                    if key in (0, 1):
                        key = content_key(base)

                    if key in keys_seen:
                        p += 1
                        continue

                    keys_seen.add(key)
                    new_count += 1

                    # Converter pixels para RGBA
                    rgba = []
                    for i in idx:
                        c = pal[i]
                        r = c & 255
                        g = (c >> 8) & 255
                        b = (c >> 16) & 255
                        a = c >> 24
                        if a >= 128:
                            a = 255
                        else:
                            a *= 2
                        rgba.extend([r, g, b, a])

                    # Escrever PNG
                    try:
                        write_png(rgba, w, h, key, args.saida)
                        with open(index_file, 'a') as f:
                            f.write(f"{key:016x}\t{w}\t{h}\t0\t0\t{key:016x}.png\n")
                            # Chave só do desenho (sem paleta): o motor tenta esta quando o jogo troca as cores
                            # da paleta em tempo real (SotC escurece/clareia). A primeira paleta vista vence.
                            bk = content_key(base)
                            if bk not in keys_seen and bk != key:
                                keys_seen.add(bk)
                                f.write(f"{bk:016x}\t{w}\t{h}\t0\t0\t{key:016x}.png\n")
                    except Exception as e:
                        print(f"Erro ao escrever {key:016x}: {e}")

                    if args.limite and valid_count >= args.limite:
                        break

                    if valid_count % 500 == 0:
                        print(f"Progresso: {valid_count} NTO2 encontrados, {new_count} novos")

        if args.limite and valid_count >= args.limite:
            break

    print(f"Total NTO2: {total_nto2}, Válidos: {valid_count}, Novos: {new_count}")

if __name__ == '__main__':
    main()

