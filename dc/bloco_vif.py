"""Desmonta/remonta blocos VIF (lista de comandos) byte a byte. Rascunho: IA local qwen2.5-coder; corrigido."""
import os
import struct
import sys

def decode(block: bytes) -> list:
    items = []; pos = 0
    while pos < len(block):
        if pos % 4: raise ValueError('unaligned')
        code = struct.unpack_from('<I', block, pos)[0]; pos += 4
        cmd = (code >> 24) & 0x7F; num = (code >> 16) & 0xFF; imm = code & 0xFFFF
        if cmd >= 0x60:   # UNPACK
            comps = ((cmd >> 2) & 3) + 1; width = [32, 16, 8, 4][cmd & 3]; n = num or 256
            size = comps * ((width * n) // 8)
            data = block[pos:pos + size]; pos += size
            padded = (pos + 3) // 4 * 4
            pad = block[pos:padded]; pos = padded
            items.append({'kind': 'unpack', 'code': code, 'data': data, 'pad': pad})
        elif cmd in (0x30, 0x31):   # STROW, STCOL: 16 bytes follow
            items.append({'kind': 'code', 'code': code, 'data': block[pos:pos + 16]}); pos += 16
        elif cmd == 0x20:           # STMASK: 4 bytes follow
            items.append({'kind': 'code', 'code': code, 'data': block[pos:pos + 4]}); pos += 4
        else:
            items.append({'kind': 'code', 'code': code, 'data': b''})
    return items

def encode(items: list) -> bytes:
    out = bytearray()
    for it in items: out += struct.pack('<I', it['code']); out += it['data']; out += it.get('pad', b'')
    return bytes(out)

def unpack_info(code: int) -> dict:
    cmd = (code >> 24) & 0x7F
    return {'comps': ((cmd >> 2) & 3) + 1, 'width': [32, 16, 8, 4][cmd & 3], 'num': ((code >> 16) & 0xFF) or 256, 'addr': code & 0x3FF, 'unsigned': (code >> 14) & 1, 'tops': (code >> 15) & 1}

def make_unpack_code(comps: int, width: int, num: int, addr: int, unsigned: bool, tops: bool) -> int:
    cmd = 0x60 | ((comps - 1) << 2) | {32: 0, 16: 1, 8: 2, 4: 3}[width]
    imm = (addr & 0x3FF) | (int(unsigned) << 14) | (int(tops) << 15)
    return (cmd << 24) | ((num & 0xFF) << 16) | imm

def main():
    if len(sys.argv) != 2:
        print("Usage: python bloco_vif.py <directory>")
        sys.exit(1)

    directory = sys.argv[1]
    if not os.path.isdir(directory):
        print(f"Error: {directory} is not a directory")
        sys.exit(1)

    ok_count = 0
    different_count = 0
    error_count = 0
    different_files = []

    for filename in os.listdir(directory):
        if filename.endswith('.bin'):
            file_path = os.path.join(directory, filename)
            try:
                with open(file_path, 'rb') as f:
                    b = f.read()
                    decoded = decode(b)
                    encoded = encode(decoded)
                    if encoded == b:
                        ok_count += 1
                    else:
                        different_count += 1
                        different_files.append(filename)
                        if len(different_files) == 5:
                            break
            except Exception as e:
                error_count += 1
                print(f"Error processing {filename}: {e}")

    print(f"OK: {ok_count}")
    print(f"Different: {different_count}")
    print(f"Errors: {error_count}")
    if different_files:
        print("First 5 different files:")
        for file in different_files:
            print(file)

if __name__ == "__main__":
    main()
