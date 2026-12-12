import struct as s
import pathlib
from typing import List, Dict, Any

def _parse_utf(utf_bytes: bytes) -> List[Dict[str, Any]]:
    if not isinstance(utf_bytes, (bytes, bytearray)) or len(utf_bytes) < 32 or bytes(utf_bytes[:4]) != b'@UTF':
        raise ValueError("Magic UTF inválido")
    try:
        hdr = s.unpack('>4sIIIIIHHI', bytes(utf_bytes[:32]))
    except Exception as e:
        raise ValueError("UTF corrompido") from e
    end = hdr[1] + 8
    ro = hdr[2] + 8
    so = hdr[3] + 8
    do = hdr[4] + 8
    cols = hdr[6]
    width = hdr[7]
    rows = hdr[8]
    if end > len(utf_bytes):
        raise ValueError("UTF truncado")
    if not (32 <= ro <= so <= do <= end):
        raise ValueError("UTF corrompido")
    schema = bytes(utf_bytes[32:ro])
    rdata = bytes(utf_bytes[ro:so])
    strings = bytes(utf_bytes[so:do])
    payload = bytes(utf_bytes[do:end])
    if len(schema) < cols * 5:
        raise ValueError("Schema UTF corrompido")
    coldefs = []
    off = 0
    for _ in range(cols):
        if off + 5 > len(schema):
            raise ValueError("Schema UTF corrompido")
        typ = schema[off] & 0x0F
        name_off = s.unpack('>I', schema[off + 1:off + 5])[0]
        if name_off >= len(strings):
            raise ValueError("Offset de nome UTF inválido")
        raw_name = strings[name_off:].split(b'\0')[0]
        try:
            name = raw_name.decode('utf-8')
        except Exception as e:
            raise ValueError("Nome UTF corrompido") from e
        coldefs.append((name, typ))
        off += 5
    fmt_map = {2: '>H', 4: '>I', 6: '>Q'}
    expected_width = 0
    for _, typ in coldefs:
        if typ == 11:
            expected_width += 8
        elif typ in fmt_map:
            expected_width += s.calcsize(fmt_map[typ])
        else:
            raise ValueError("Tipo numérico UTF inválido")
    if rows > 0 and cols > 0:
        if width < expected_width:
            raise ValueError("UTF corrompido")
        if rows * width > len(rdata):
            raise ValueError("Rdata UTF truncado")
    rows_data = []
    for i in range(rows):
        row: Dict[str, Any] = {}
        rdata_off = i * width
        for name, typ in coldefs:
            if typ == 11:
                if rdata_off + 8 > len(rdata):
                    raise ValueError("Rdata UTF truncado")
                data_off, length = s.unpack('>II', rdata[rdata_off:rdata_off + 8])
                if data_off + length > len(payload):
                    raise ValueError("Blob UTF fora dos limites")
                row[name] = payload[data_off:data_off + length]
                rdata_off += 8
            else:
                fmt = fmt_map.get(typ)
                if not fmt:
                    raise ValueError("Tipo numérico UTF inválido")
                sz = s.calcsize(fmt)
                if rdata_off + sz > len(rdata):
                    raise ValueError("Rdata UTF truncado")
                row[name] = s.unpack(fmt, rdata[rdata_off:rdata_off + sz])[0]
                rdata_off += sz
        rows_data.append(row)
    return rows_data

def _read_packet(data: bytes, offset: int, expected_magic: bytes) -> bytes:
    if offset < 0 or offset + 16 > len(data):
        raise ValueError("Arquivo truncado no cabeçalho do pacote")
    magic = data[offset:offset + 4]
    if magic != expected_magic:
        raise ValueError("Magic inválido")
    payload_len = s.unpack('<Q', data[offset + 8:offset + 16])[0]
    payload_start = offset + 16
    payload_end = payload_start + payload_len
    if payload_end > len(data):
        raise ValueError("Pacote truncado")
    return data[payload_start:payload_end]

def _aligned(value: int, align: int) -> int:
    return ((value + align - 1) // align) * align

def listar(caminho: str) -> List[Dict]:
    path = pathlib.Path(caminho)
    with open(path, 'rb') as f:
        data = f.read()
    if len(data) < 16:
        raise ValueError("Arquivo truncado")
    cpk_payload = _read_packet(data, 0, b'CPK ')
    cpk_rows = _parse_utf(cpk_payload)
    if not cpk_rows:
        raise ValueError("CPK header vazio")
    cpk_row = cpk_rows[0]
    itoc_offset = cpk_row.get('ItocOffset')
    content_offset = cpk_row.get('ContentOffset')
    align = cpk_row.get('Align')
    if itoc_offset is None or content_offset is None or align is None:
        raise ValueError("Campos obrigatórios ausentes no CPK header")
    if not isinstance(align, int) or align <= 0:
        raise ValueError("Align inválido")
    if itoc_offset >= len(data):
        raise ValueError("Offset ITOC fora dos limites")
    itoc_payload = _read_packet(data, int(itoc_offset), b'ITOC')
    itoc_rows = _parse_utf(itoc_payload)
    if not itoc_rows:
        raise ValueError("ITOC vazio")
    itoc_row = itoc_rows[0]
    datal_blob = itoc_row.get('DataL')
    datah_blob = itoc_row.get('DataH')
    if datal_blob is None or datah_blob is None:
        raise ValueError("Blobs DataL/DataH ausentes no ITOC")
    lo_rows = _parse_utf(datal_blob)
    hi_rows = _parse_utf(datah_blob)
    merged: Dict[int, Dict[str, int]] = {}
    for row in list(lo_rows) + list(hi_rows):
        id_val = row.get('ID')
        file_size = row.get('FileSize')
        extract_size = row.get('ExtractSize')
        if id_val is None or file_size is None or extract_size is None:
            raise ValueError("Campos obrigatórios ausentes em DataL/DataH")
        if id_val in merged:
            raise ValueError("ID duplicado")
        merged[id_val] = {'FileSize': file_size, 'ExtractSize': extract_size}
    offset = _aligned(int(content_offset), align)
    result: List[Dict] = []
    for id_val in sorted(merged.keys()):
        entry = merged[id_val]
        size = entry['FileSize']
        extracted = entry['ExtractSize']
        if offset + size > len(data):
            raise ValueError("Arquivo truncado")
        result.append({
            'nome': f"{id_val:04d}",
            'offset': offset,
            'tamanho': size,
            'tamanho_extraido': extracted
        })
        offset += _aligned(size, align)
    return result
