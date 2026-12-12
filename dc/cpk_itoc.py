import struct as s
import pathlib
from typing import List, Dict, Tuple, Any

def _parse_utf(utf_bytes: bytes) -> Tuple[List[Tuple[str, int]], List[Dict[str, Any]]]:
    if len(utf_bytes) < 32 or utf_bytes[:4] != b'@UTF':
        raise ValueError("Magic UTF inválido")
    hdr = s.unpack('>4sIIIIIHHI', utf_bytes[:32])
    end = hdr[1] + 8
    ro = hdr[2] + 8
    so = hdr[3] + 8
    do = hdr[4] + 8
    cols = hdr[6]
    width = hdr[7]
    rows = hdr[8]
    if end > len(utf_bytes):
        raise ValueError("UTF truncado")
    schema = utf_bytes[32:ro]
    rdata = utf_bytes[ro:so]
    strings = utf_bytes[so:do]
    payload = utf_bytes[do:end]
    coldefs = []
    off = 0
    for _ in range(cols):
        if off + 5 > len(schema):
            raise ValueError("Schema UTF corrompido")
        typ = schema[off] & 0x0F
        name_off = s.unpack('>I', schema[off+1:off+5])[0]
        if name_off >= len(strings):
            raise ValueError("Offset de nome UTF inválido")
        name = strings[name_off:].split(b'\0')[0].decode('utf-8')
        coldefs.append((name, typ))
        off += 5
    rows_data = []
    for i in range(rows):
        row = {}
        rdata_off = i * width
        for name, typ in coldefs:
            if typ == 11:
                if rdata_off + 8 > len(rdata):
                    raise ValueError("Rdata UTF truncado")
                data_off, length = s.unpack('>II', rdata[rdata_off:rdata_off+8])
                if data_off + length > len(payload):
                    raise ValueError("Blob UTF fora dos limites")
                row[name] = payload[data_off:data_off+length]
                rdata_off += 8
            else:
                fmt_map = {2: '>H', 4: '>I', 6: '>Q'}
                fmt = fmt_map.get(typ)
                if not fmt:
                    raise ValueError("Tipo numérico UTF inválido")
                sz = s.calcsize(fmt)
                if rdata_off + sz > len(rdata):
                    raise ValueError("Rdata UTF truncado")
                row[name] = s.unpack(fmt, rdata[rdata_off:rdata_off+sz])[0]
                rdata_off += sz
        rows_data.append(row)
    return coldefs, rows_data

def _read_packet(data: bytes, offset: int, expected_magic: bytes) -> bytes:
    if offset + 16 > len(data):
        raise ValueError("Arquivo truncado no cabeçalho do pacote")
    magic = data[offset:offset+4]
    if magic != expected_magic:
        raise ValueError(f"Magic {expected_magic.decode()} inválido")
    payload_len = s.unpack('<Q', data[offset+8:offset+16])[0]
    payload_start = offset + 16
    payload_end = payload_start + payload_len
    if payload_end > len(data):
        raise ValueError("Pacote truncado")
    return data[payload_start:payload_end]

def listar(caminho: str) -> List[Dict]:
    path = pathlib.Path(caminho)
    with open(path, 'rb') as f:
        data = f.read()
    if len(data) < 512:
        raise ValueError("Arquivo truncado")
    cpk_payload = _read_packet(data, 0, b'CPK ')
    _, cpk_rows = _parse_utf(cpk_payload)
    if not cpk_rows:
        raise ValueError("CPK header vazio")
    cpk_row = cpk_rows[0]
    itoc_offset = cpk_row.get('ItocOffset')
    content_offset = cpk_row.get('ContentOffset')
    align = cpk_row.get('Align')
    if itoc_offset is None or content_offset is None or align is None:
        raise ValueError("Campos obrigatórios ausentes no CPK header")
    if itoc_offset >= len(data):
        raise ValueError("Offset ITOC fora dos limites")
    itoc_payload = _read_packet(data, itoc_offset, b'ITOC')
    _, itoc_rows = _parse_utf(itoc_payload)
    if not itoc_rows:
        raise ValueError("ITOC vazio")
    itoc_row = itoc_rows[0]
    datal_blob = itoc_row.get('DataL')
    datah_blob = itoc_row.get('DataH')
    if datal_blob is None or datah_blob is None:
        raise ValueError("Blobs DataL/DataH ausentes no ITOC")
    _, lo_rows = _parse_utf(datal_blob)
    _, hi_rows = _parse_utf(datah_blob)
    merged = {}
    for row in lo_rows:
        id_val = row['ID']
        if id_val in merged:
            raise ValueError("ID duplicado")
        merged[id_val] = {'FileSize': row['FileSize'], 'ExtractSize': row['ExtractSize']}
    for row in hi_rows:
        id_val = row['ID']
        if id_val in merged:
            raise ValueError("ID duplicado")
        merged[id_val] = {'FileSize': row['FileSize'], 'ExtractSize': row['ExtractSize']}
    base = (content_offset + align - 1) // align * align
    result = []
    for id_val in sorted(merged.keys()):
        entry = merged[id_val]
        size = entry['FileSize']
        extracted = entry['ExtractSize']
        result.append({
            'nome': f"{id_val:04d}",
            'offset': base,
            'tamanho': size,
            'tamanho_extraido': extracted
        })
        base += (size + align - 1) // align * align
    return result
