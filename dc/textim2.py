import struct
import zlib
import mmap
import os
import sys
import argparse
from collections import defaultdict

M = 0xFFFFFFFFFFFFFFFF

def mix(h, v):
    h ^= (v + 0x9E3779B97F4A7C15 + (h << 6) + (h >> 2)) & M
    h = (h * 0xBF58476D1CE4E5B9) & M
    return h

def mix64(a, b):
    z = a ^ ((b + 0x9E3779B97F4A7C15 + (a << 6) + (a >> 2)) & M)
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & M
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & M
    return z ^ (z >> 31)

def fnv(entries, mask):
    h = 0xcbf29ce484222325
    for e in entries:
        h ^= (e & mask)
        h = (h * 0x100000001b3) & M
    return h

def content_key(p):
    n = len(p)
    h = (n * 0x9E3779B97F4A7C15) & M
    step = max(8, (n // 64) & ~7)
    i = 0
    while i + 8 <= n:
        v = int.from_bytes(p[i:i+8], 'little')
        h = mix(h, v)
        i += step
    m = min(n, 8)
    if m > 0:
        v = int.from_bytes(p[n-m:n], 'little')
        h = mix(h, v)
    return h

def swizzle_256(i):
    return (i & ~0x18) | ((i & 0x08) << 1) | ((i & 0x10) >> 1)

def write_png(data, width, height, key, output_dir):
    def crc32(data):
        return zlib.crc32(data) & 0xFFFFFFFF

    # PNG signature
    png_sig = b'\x89PNG\r\n\x1a\n'
    out = [png_sig]

    # IHDR chunk
    ihdr_data = struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)
    ihdr = struct.pack('>I4s', len(ihdr_data), b'IHDR') + ihdr_data
    ihdr += struct.pack('>I', crc32(ihdr[4:]))
    out.append(ihdr)

    # IDAT chunk
    filtered = bytearray()
    for y in range(height):
        filtered.append(0)  # filter type 0
        start = y * width * 4
        end = start + width * 4
        filtered.extend(data[start:end])

    compressed = zlib.compress(bytes(filtered), wbits=15)
    idat = struct.pack('>I4s', len(compressed), b'IDAT') + compressed
    idat += struct.pack('>I', crc32(idat[4:]))
    out.append(idat)

    # IEND chunk
    iend = struct.pack('>I4s', 0, b'IEND')
    iend += struct.pack('>I', crc32(iend[4:]))
    out.append(iend)

    path = os.path.join(output_dir, f"{key:016x}.png")
    with open(path, 'wb') as f:
        f.write(b''.join(out))

def parse_tim2_header(data, offset):
    if len(data) < offset + 16:
        return None
    magic = data[offset:offset+4]
    if magic != b'TIM2':
        return None
    version, fmt, count = struct.unpack('<BBH', data[offset+4:offset+8])
    if not (1 <= count <= 64 and version <= 4 and fmt in (0, 1)):
        return None
    pic_offset = offset + 16 if fmt == 0 else offset + 128
    return pic_offset, count

def parse_picture_header(data, offset):
    if len(data) < offset + 24:
        return None
    header = struct.unpack('<IIIHHBBBBHH', data[offset:offset+24])
    total_size, clut_size, image_size, header_size, clut_colors, pict_format, mipmaps, clut_type, image_type, width, height = header
    if not (8 <= width <= 1024 and 8 <= height <= 1024 and header_size >= 48):
        return None
    if offset + total_size > len(data):
        return None
    if image_type not in (3, 4, 5):
        return None
    return {
        'total_size': total_size,
        'clut_size': clut_size,
        'image_size': image_size,
        'header_size': header_size,
        'clut_colors': clut_colors,
        'pict_format': pict_format,
        'mipmaps': mipmaps,
        'clut_type': clut_type,
        'image_type': image_type,
        'width': width,
        'height': height
    }

def read_clut(data, offset, clut_size, clut_colors, clut_type):
    if clut_size < 0 or clut_colors <= 0:
        return None
    entry_size = 2 if (clut_type & 0x3F) == 1 else 4 if (clut_type & 0x3F) == 3 else 0
    if not entry_size:
        return None
    entries = []
    for i in range(clut_colors):
        pos = offset + i * entry_size
        if pos + entry_size > len(data):
            return None
        val = int.from_bytes(data[pos:pos+entry_size], 'little')
        entries.append(val)
    return entries

def read_image_data(data, offset, image_size, width, height, image_type):
    size = width * height
    if image_type == 3:
        size *= 4
    elif image_type == 5:
        pass
    elif image_type == 4:
        size //= 2
    else:
        return None
    if offset + size > len(data):
        return None
    return data[offset:offset+size]

def decode_pixel_32bit(data, width, height):
    pixels = []
    for i in range(0, len(data), 4):
        b = data[i]
        g = data[i+1]
        r = data[i+2]
        a = data[i+3]
        if a >= 128:
            a = 255
        else:
            a *= 2
        pixels.append((r, g, b, a))
    return pixels

def decode_pixel_8bit(data, width, height, clut):
    pixels = []
    for i in range(len(data)):
        idx = data[i]
        if idx >= len(clut):
            continue
        val = clut[idx]
        r = (val & 0xFF)
        g = (val >> 8) & 0xFF
        b = (val >> 16) & 0xFF
        a = (val >> 24) & 0xFF
        if a >= 128:
            a = 255
        else:
            a *= 2
        pixels.append((r, g, b, a))
    return pixels

def decode_pixel_4bit(data, width, height, clut):
    pixels = []
    for i in range(len(data)):
        val = data[i]
        l = val & 0xF
        h = (val >> 4) & 0xF
        for nibble in [l, h]:
            if nibble >= len(clut):
                continue
            val = clut[nibble]
            r = (val & 0xFF)
            g = (val >> 8) & 0xFF
            b = (val >> 16) & 0xFF
            a = (val >> 24) & 0xFF
            if a >= 128:
                a = 255
            else:
                a *= 2
            pixels.append((r, g, b, a))
    return pixels

def process_file(filename, output_dir, existing_keys):
    try:
        with open(filename, 'rb') as f:
            data = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        offset = 0
        found = 0
        while True:
            pos = data.find(b'TIM2', offset)
            if pos == -1:
                break
            header = parse_tim2_header(data, pos)
            if not header:
                offset = pos + 1
                continue
            pic_offset, count = header
            for i in range(count):
                pic_header = parse_picture_header(data, pic_offset)
                if not pic_header:
                    break
                image_type = pic_header['image_type']
                width = pic_header['width']
                height = pic_header['height']
                header_size = pic_header['header_size']
                clut_size = pic_header['clut_size']
                image_size = pic_header['image_size']
                clut_colors = pic_header['clut_colors']
                clut_type = pic_header['clut_type']
                total_size = pic_header['total_size']

                image_data_offset = pic_offset + header_size
                clut_data_offset = image_data_offset + image_size

                image_data = read_image_data(data, image_data_offset, image_size, width, height, image_type)
                if not image_data:
                    break

                clut = None
                if clut_size > 0 and clut_colors > 0:
                    clut = read_clut(data, clut_data_offset, clut_size, clut_colors, clut_type)
                    if not clut:
                        break
                    if image_type == 5 and (clut_type & 0x80) == 0:
                        # swizzle palette
                        pal = [0] * len(clut)
                        for j in range(len(clut)):
                            idx = swizzle_256(j)
                            pal[idx] = clut[j]
                        clut = pal

                key = None
                if image_type == 3:
                    key = content_key(image_data)
                elif image_type in (4, 5):
                    base = content_key(image_data)
                    pal = [clut[i] for i in range(len(clut))]
                    key = mix64(base, fnv(pal, M))
                    if key in (0, 1):
                        key = base

                if key is not None and key not in existing_keys:
                    existing_keys.add(key)
                    found += 1
                    pixels = []
                    if image_type == 3:
                        pixels = decode_pixel_32bit(image_data, width, height)
                    elif image_type == 5:
                        pixels = decode_pixel_8bit(image_data, width, height, clut)
                    elif image_type == 4:
                        pixels = decode_pixel_4bit(image_data, width, height, clut)

                    rgba_data = []
                    for r, g, b, a in pixels:
                        rgba_data.extend([r, g, b, a])
                    write_png(rgba_data, width, height, key, output_dir)
            offset = pic_offset + total_size
        return found
    except Exception as e:
        print(f"Error processing {filename}: {e}")
        return 0

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--saida', required=True, help='Output directory')
    parser.add_argument('--jogo-tsv', help='Existing textures_index.tsv file')
    parser.add_argument('files', nargs='+', help='Input files or directories')
    args = parser.parse_args()

    output_dir = args.saida
    os.makedirs(output_dir, exist_ok=True)

    existing_keys = set()
    index_file = os.path.join(output_dir, 'textures_index.tsv')
    if args.jogo_tsv and os.path.exists(args.jogo_tsv):
        with open(args.jogo_tsv, 'r') as f:
            for line in f:
                if line.startswith('#'):
                    continue
                parts = line.strip().split('\t')
                if len(parts) >= 1:
                    try:
                        key = int(parts[0], 16)
                        existing_keys.add(key)
                    except ValueError:
                        pass
    elif os.path.exists(index_file):
        with open(index_file, 'r') as f:
            for line in f:
                if line.startswith('#'):
                    continue
                parts = line.strip().split('\t')
                if len(parts) >= 1:
                    try:
                        key = int(parts[0], 16)
                        existing_keys.add(key)
                    except ValueError:
                        pass

    total_new = 0
    progress_count = 0
    for path in args.files:
        if os.path.isdir(path):
            for root, _, files in os.walk(path):
                for file in files:
                    full_path = os.path.join(root, file)
                    new = process_file(full_path, output_dir, existing_keys)
                    total_new += new
                    progress_count += 1
                    if progress_count % 500 == 0:
                        print(f"Processed {progress_count} files, found {total_new} new textures")
        else:
            new = process_file(path, output_dir, existing_keys)
            total_new += new
            progress_count += 1
            if progress_count % 500 == 0:
                print(f"Processed {progress_count} files, found {total_new} new textures")

    # Write index file
    with open(index_file, 'w') as f:
        f.write("# key_hex\twidth\theight\tmtime_ns\tsize_bytes\trel_path\n")
        for key in sorted(existing_keys):
            path = f"{key:016x}.png"
            f.write(f"{key:016x}\t0\t0\t0\t0\t{path}\n")

    print(f"Total found: {total_new}")

if __name__ == '__main__':
    main()

