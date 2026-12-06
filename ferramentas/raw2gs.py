import argparse
import struct
import sys

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('RAW', help='Input raw GS packet stream file')
    parser.add_argument('OUT', help='Output GS dump file')
    parser.add_argument('--inicio', type=int, default=0, help='Start VSync index (default: 0)')
    parser.add_argument('--fim', type=int, required=True, help='End VSync index (inclusive)')
    
    args = parser.parse_args()
    
    STATE_SIZE = 4194760
    SERIAL = b"SCUS-97399"
    
    # Prepare output header
    header_size = 36 + len(SERIAL)
    state_version = 8
    state_size = STATE_SIZE
    serial_offset = 36
    serial_size = len(SERIAL)
    crc = 0
    screenshot_width = 0
    screenshot_height = 0
    screenshot_offset = 36 + len(SERIAL)
    screenshot_size = 0
    
    header = struct.pack('<11I',
                         0xFFFFFFFF,
                         header_size,
                         state_version,
                         state_size,
                         serial_offset,
                         serial_size,
                         crc,
                         screenshot_width,
                         screenshot_height,
                         screenshot_offset,
                         screenshot_size)
    
    # Serial
    header += SERIAL
    
    # State data
    state_data = struct.pack('<I', 8) + b'\x00' * (STATE_SIZE - 4)
    # Last 4 bytes set to float 1.0
    state_data = state_data[:-4] + struct.pack('<f', 1.0)
    
    header += state_data
    
    # Priv registers initial state (8192 zero bytes)
    priv_state = b'\x00' * 8192
    
    with open(args.RAW, 'rb') as fin:
        with open(args.OUT, 'wb') as fout:
            vsync_count = 0
            recording = False
            last_priv = b'\x00' * 8192
            
            while True:
                try:
                    packet_id = fin.read(1)
                    if not packet_id:
                        break
                    
                    packet_id = ord(packet_id)
                    
                    if packet_id == 0:  # Transfer
                        path = struct.unpack('<B', fin.read(1))[0]
                        size = struct.unpack('<I', fin.read(4))[0]
                        
                        if recording:
                            fout.write(packet_id.to_bytes(1, 'little'))
                            fout.write(path.to_bytes(1, 'little'))
                            fout.write(struct.pack('<I', size))
                            # Copy data in chunks
                            remaining = size
                            while remaining > 0:
                                chunk_size = min(16 * 1024 * 1024, remaining)
                                data = fin.read(chunk_size)
                                if len(data) != chunk_size:
                                    raise EOFError("Truncated packet")
                                fout.write(data)
                                remaining -= chunk_size
                        else:
                            # Skip data
                            fin.seek(size, 1)
                            
                    elif packet_id == 1:  # VSync
                        field = struct.unpack('<B', fin.read(1))[0]
                        
                        if not recording and vsync_count == args.inicio:
                            # Start recording
                            recording = True
                            fout.write(header)
                            fout.write(last_priv)
                        
                        if recording:
                            fout.write(packet_id.to_bytes(1, 'little'))
                            fout.write(field.to_bytes(1, 'little'))
                        
                        vsync_count += 1
                        
                        if vsync_count > args.fim:
                            break
                        
                        if vsync_count % 500 == 0:
                            print(f"Progress: {vsync_count} vsyncs", file=sys.stderr)
                            
                    elif packet_id == 2:  # ReadFIFO
                        size = struct.unpack('<I', fin.read(4))[0]
                        
                        if recording:
                            fout.write(packet_id.to_bytes(1, 'little'))
                            fout.write(struct.pack('<I', size))

                    elif packet_id == 3:  # PrivRegisters
                        # Read 8192 bytes
                        priv_data = fin.read(8192)
                        if len(priv_data) != 8192:
                            raise EOFError("Truncated PrivRegisters packet")
                        
                        last_priv = priv_data
                        
                        if recording:
                            fout.write(packet_id.to_bytes(1, 'little'))
                            fout.write(priv_data)
                            
                    else:  # Unknown packet type
                        print(f"Unknown packet ID {packet_id}", file=sys.stderr)
                        break
                        
                except EOFError:
                    break
            
            if recording:
                # Print stats
                pos = fout.tell()
                mb = pos / (1024 * 1024)
                print(f"Wrote {vsync_count - args.inicio} vsyncs, output size: {mb:.2f} MB", file=sys.stderr)

if __name__ == '__main__':
    main()

