"""Blocos VIF das malhas do PS2 (Deck Commander, modelagem): lê os UNPACK e altera posições/cores mantendo o tamanho.
Rascunho: IA local qwen2.5-coder; corrigido."""
import struct
import os
import argparse

def iter_unpacks(block: bytes) -> list:
    pos = 0
    result = []
    while pos < len(block):
        pos = ((pos + 3) // 4) * 4
        if pos >= len(block):
            break
        code = struct.unpack_from('<I', block, pos)[0]
        pos += 4
        cmd = (code >> 24) & 0x7F
        num = (code >> 16) & 0xFF
        if num == 0:
            num = 256  # no VIF, NUM 0 quer dizer 256
        imm = code & 0xFFFF
        if cmd > 0x60:  # UNPACK
            comps = ((cmd >> 2) & 3) + 1
            width = [32, 16, 8, 4][cmd & 3]
            size = comps * ((width * num) // 8)
            result.append({
                'cmd': cmd, 'num': num, 'comps': comps, 'width': width, 'signed': ((imm >> 14) & 1) == 0,
                'target': imm & 0x3FF, 'data_pos': pos, 'size': size
            })
            pos += size
        elif cmd == 0x30:  # STROW
            pos += 16
    return result

def scale_positions(block: bytes, factor: float) -> bytes:
    result = bytearray(block)
    unpacks = iter_unpacks(block)
    for unpack in unpacks:
        if unpack['width'] == 16 and unpack['comps'] == 4 and unpack['signed']:
            data_pos = unpack['data_pos']
            for i in range(unpack['num']):
                x, y, z, w = struct.unpack_from('<hhhh', block, data_pos + i * 8)
                x = round(x * factor)
                y = round(y * factor)
                z = round(z * factor)
                x = max(-32768, min(32767, x))
                y = max(-32768, min(32767, y))
                z = max(-32768, min(32767, z))
                struct.pack_into('<hhhh', result, data_pos + i * 8, x, y, z, w)
    return bytes(result)

def tint_colors(block: bytes, r: int, g: int, b: int) -> bytes:
    result = bytearray(block)
    unpacks = iter_unpacks(block)
    for unpack in unpacks:
        if unpack['width'] == 8 and unpack['comps'] == 4:
            data_pos = unpack['data_pos']
            for i in range(unpack['num']):
                result[data_pos + i * 4:data_pos + i * 4 + 3] = bytes((r, g, b))  # 4 bytes por vértice: R G B A
    return bytes(result)

def fnv64words(b: bytes) -> int:
    h = 0xcbf29ce484222325
    for w in struct.iter_unpack('<Q', b):
        h ^= w[0]
        h = (h * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
    return h

def main():
    parser = argparse.ArgumentParser(description='Process PS2 VIF code streams.')
    parser.add_argument('entrada_dir', type=str, help='Directory containing input files.')
    parser.add_argument('saida_dir', type=str, help='Directory to output processed files.')
    parser.add_argument('--hashes', type=str, help='Text file with one hex hash per line to process.')
    parser.add_argument('--escala', type=float, default=1.0, help='Scaling factor for vertex positions.')
    parser.add_argument('--cor', type=str, help='Tint color in format "r,g,b".')
    args = parser.parse_args()

    if not os.path.exists(args.saida_dir):
        os.makedirs(args.saida_dir)

    index_file = open(args.saida_dir + '/index.tsv', 'w')
    index_file.write("# hash\tarquivo\n")

    processed_count = 0
    if args.hashes:
        with open(args.hashes, 'r') as hashes_file:
            hashes = hashes_file.read().splitlines()
            for hash in hashes:
                input_file = args.entrada_dir + '/' + hash + '.bin'
                if os.path.exists(input_file):
                    with open(input_file, 'rb') as f:
                        block = f.read()
                    scaled_block = scale_positions(block, args.escala)
                    if args.cor:
                        r, g, b = map(int, args.cor.split(','))
                        tinted_block = tint_colors(scaled_block, r, g, b)
                    else:
                        tinted_block = scaled_block
                    output_file = args.saida_dir + '/' + hash + '.bin'
                    with open(output_file, 'wb') as f:
                        f.write(tinted_block)
                    index_file.write(hash + '\t' + hash + '.bin\n')
                    processed_count += 1

    index_file.close()
    print(f"Processed {processed_count} blocks.")

if __name__ == '__main__':
    main()
