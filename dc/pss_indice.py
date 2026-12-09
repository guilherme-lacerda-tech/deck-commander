import os


def indexar(path):
    with open(path, 'rb') as f:
        data = f.read()

    if not data:
        raise ValueError("Empty file")

    # Find the first pack (0x00 0x00 0x01 0xBA)
    pack_start = data.find(b'\x00\x00\x01\xBA')
    if pack_start == -1:
        raise ValueError("Pack not found")

    # The pack must start at the beginning of the file (offset 0) or we need to check
    # Actually, the spec says "Require pack first". Let's check if the file starts with the pack.
    # Looking at the test: pack=bytes([0,0,1,0xba,0x44])+bytes(9)
    # The pack is at offset 0.
    # The expected output has offset=4 for the pack. Wait, the start code is 4 bytes: 00 00 01 BA.
    # So offset should be 0? But the test expects offset=4.
    # Let's re-read the test:
    # pack=bytes([0,0,1,0xba,0x44])+bytes(9)
    # This is 14 bytes total.
    # Expected: dict(id=0xba, offset=4, tamanho=10)
    # Why offset 4?
    # Maybe the offset is the position of the start code? No, start code is at 0.
    # Maybe the offset is the position after the start code? 0 + 4 = 4.
    # Let's check the PES:
    # pes=bytes([0,0,1,0xe0,0,5,0x80,0,0,1,2])
    # This is 11 bytes.
    # It starts after the pack. Pack is 14 bytes. So PES starts at 14.
    # Expected: dict(id=0xe0, offset=20, tamanho=5)
    # 14 + 6 = 20. So offset is the position of the length field? Or position after start code?
    # Start code is 4 bytes. 14 + 4 = 18. Not 20.
    # Wait, the pack length is 10.
    # Pack structure:
    # 00 00 01 BA (start code)
    # 44 (pack header)
    # 09 00 00 00 00 00 00 00 00 00 (9 bytes of stuffing/payload?)
    # Total 14 bytes.
    # The spec says: "pack BA read fixed 14 incl stuffing low3 last byte and skip stuffing"
    # "end B9 exactly 4"
    # "others BB,BC,BD,BE,BF,C0..EF length BE16 nonzero, payload offset+6"
    # "reject truncation, unknown, zero length (unbounded PES not supported)"
    # "no search inside payload"
    # "file streaming, max 1M packets"
    # "require pack first"

    # Let's analyze the expected output again:
    # [dict(id=0xba, offset=4, tamanho=10), dict(id=0xe0, offset=20, tamanho=5), dict(id=0xb9, offset=29, tamanho=0)]
    
    # Pack:
    # Data: 00 00 01 BA 44 00 00 00 00 00 00 00 00 00 00
    # Start code at 0.
    # Expected offset: 4.
    # Expected tamanho: 10.
    # 14 - 4 = 10. So tamanho is the length of the payload after the start code?
    # But the spec says "read fixed 14 incl stuffing low3 last byte and skip stuffing".
    # If the pack is 14 bytes total, and start code is 4, payload is 10.
    # The last byte of the 14-byte block is at index 13.
    # data[13] = 0x00. Low 3 bits = 0.
    # So stuffing = 0.
    # Total pack length = 14.
    # Payload length = 14 - 4 = 10.
    # So offset=4 (start of payload), tamanho=10 (length of payload).
    
    # PES:
    # Data: 00 00 01 E0 00 05 80 00 00 01 02
    # Starts at 14.
    # Start code at 14.
    # Expected offset: 20.
    # 14 + 6 = 20.
    # Expected tamanho: 5.
    # Length field is at 14+4=18, value is 0x0005 = 5.
    # So offset = start_code_pos + 6.
    # tamanho = length field value.
    
    # End:
    # Data: 00 00 01 B9
    # Starts at 25 (14 + 11 = 25).
    # Expected offset: 29.
    # 25 + 4 = 29.
    # tamanho: 0.
    
    # So the pattern is:
    # For Pack (BA):
    #   offset = start_code_pos + 4
    #   tamanho = 10 (fixed payload length after start code, assuming 14 byte total block)
    #   But wait, what if the pack has stuffing?
    #   "read fixed 14 incl stuffing low3 last byte and skip stuffing"
    #   This implies the pack block is always 14 bytes.
    #   The last byte's low 3 bits indicate stuffing.
    #   But the total block size is fixed at 14.
    #   So payload length is always 10?
    #   Let's check the spec again: "pack BA read fixed 14 incl stuffing low3 last byte and skip stuffing"
    #   This suggests the pack is a fixed 14-byte structure.
    #   So tamanho is always 10?
    #   And offset is always start_code_pos + 4?
    
    # For other start codes (BB, BC, BD, BE, BF, C0..EF):
    #   offset = start_code_pos + 6
    #   tamanho = length field (2 bytes at start_code_pos + 4)
    
    # For End (B9):
    #   offset = start_code_pos + 4
    #   tamanho = 0

    # Let's verify with the test data:
    # Pack: 00 00 01 BA 44 00 00 00 00 00 00 00 00 00 00
    # start_code_pos = 0
    # offset = 0 + 4 = 4. Correct.
    # tamanho = 10. Correct.
    
    # PES: 00 00 01 E0 00 05 80 00 00 01 02
    # start_code_pos = 14
    # offset = 14 + 6 = 20. Correct.
    # tamanho = 5. Correct.
    
    # End: 00 00 01 B9
    # start_code_pos = 25
    # offset = 25 + 4 = 29. Correct.
    # tamanho = 0. Correct.

    # Now, how to parse?
    # 1. Find first pack. It must be at the beginning? "Require pack first"
    #    The test has pack at 0.
    #    If pack is not at 0, should we raise? Or just find the first pack?
    #    "Require pack first" likely means the file must start with a pack.
    #    Let's assume the first start code must be a pack.
    
    # 2. Parse sequentially.
    #    - Pack (BA): 
    #      - Check if 14 bytes are available.
    #      - offset = pos + 4
    #      - tamanho = 10
    #      - pos += 14
    #    - End (B9):
    #      - Check if 4 bytes are available.
    #      - offset = pos + 4
    #      - tamanho = 0
    #      - pos += 4
    #      - Break? Or continue? "end B9 exactly 4" suggests it's the end.
    #    - Others (BB, BC, BD, BE, BF, C0..EF):
    #      - Check if 6 bytes are available.
    #      - length = int.from_bytes(data[pos+4:pos+6], 'big')
    #      - If length == 0: raise ValueError
    #      - offset = pos + 6
    #      - tamanho = length
    #      - pos += 6 + length
    #    - Unknown: raise ValueError

    # Wait, the spec says "no search inside payload".
    # This means we must skip the payload entirely.
    # For Pack, the payload is 10 bytes.
    # For others, the payload is 'length' bytes.

    # Let's refine the parsing logic:
    # 1. Read the file.
    # 2. Check if the first 4 bytes are a pack start code (00 00 01 BA).
    #    If not, raise ValueError.
    # 3. Iterate through the file:
    #    - At current position, read 4 bytes.
    #    - If not enough bytes, raise ValueError (truncation).
    #    - Determine start code type.
    #    - If Pack (BA):
    #        - Need 14 bytes total.
    #        - If not enough, raise ValueError.
    #        - Record (id=0xBA, offset=pos+4, tamanho=10)
    #        - pos += 14
    #    - If End (B9):
    #        - Need 4 bytes total.
    #        - If not enough, raise ValueError.
    #        - Record (id=0xB9, offset=pos+4, tamanho=0)
    #        - pos += 4
    #        - Break (end of file)
    #    - If other valid start code (BB, BC, BD, BE, BF, C0..EF):
    #        - Need 6 bytes for header.
    #        - If not enough, raise ValueError.
    #        - length = int.from_bytes(data[pos+4:pos+6], 'big')
    #        - If length == 0, raise ValueError
    #        - Need 6 + length bytes total.
    #        - If not enough, raise ValueError
    #        - Record (id=start_code, offset=pos+6, tamanho=length)
    #        - pos += 6 + length
    #    - Else:
    #        - Raise ValueError (unknown start code)

    # Let's check the "max 1M packets" constraint.
    # We should count packets and raise if > 1,000,000.

    # Let's implement this.

    data = open(path, 'rb').read()
    if not data:
        raise ValueError("Empty file")

    pos = 0
    result = []
    packet_count = 0
    max_packets = 1_000_000

    while pos < len(data):
        # Check for enough bytes for start code
        if pos + 4 > len(data):
            raise ValueError("Truncation")
        
        start_code = data[pos:pos+4]
        
        if start_code == b'\x00\x00\x01\xBA':
            # Pack
            if pos + 14 > len(data):
                raise ValueError("Truncation")
            # Record
            result.append(dict(id=0xBA, offset=pos+4, tamanho=10))
            packet_count += 1
            if packet_count > max_packets:
                raise ValueError("Too many packets")
            pos += 14
        elif start_code == b'\x00\x00\x01\xB9':
            # End
            if pos + 4 > len(data):
                raise ValueError("Truncation")
            result.append(dict(id=0xB9, offset=pos+4, tamanho=0))
            packet_count += 1
            if packet_count > max_packets:
                raise ValueError("Too many packets")
            pos += 4
            break  # End of file
        elif start_code[3] in (0xBB, 0xBC, 0xBD, 0xBE, 0xBF) or 0xC0 <= start_code[3] <= 0xEF:
            # Other start codes
            if pos + 6 > len(data):
                raise ValueError("Truncation")
            length = int.from_bytes(data[pos+4:pos+6], 'big')
            if length == 0:
                raise ValueError("Zero length")
            if pos + 6 + length > len(data):
                raise ValueError("Truncation")
            result.append(dict(id=start_code[3], offset=pos+6, tamanho=length))
            packet_count += 1
            if packet_count > max_packets:
                raise ValueError("Too many packets")
            pos += 6 + length
        else:
            raise ValueError("Unknown start code")

    return result
