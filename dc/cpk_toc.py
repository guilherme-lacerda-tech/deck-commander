import struct
import pathlib
from typing import List, Dict, Union, BinaryIO, Tuple, Optional

from .cpk_itoc import _aligned, _parse_utf, _read_packet

def listar(fonte: Union[str, pathlib.Path, bytes, BinaryIO]) -> List[Dict[str, Union[str, int]]]:
    if isinstance(fonte, (str, pathlib.Path)):
        with open(fonte, 'rb') as f:
            data = f.read()
    elif isinstance(fonte, bytes):
        data = fonte
    else:
        data = fonte.read()

    if len(data) < 16:
        raise ValueError("Arquivo truncado")

    magic = data[0:4]
    if magic != b'CPK ':
        raise ValueError("cifrad: magic do cabeçalho inválido")

    zero = data[4:8]
    if any(z != 0 for z in zero):
        raise ValueError("Estrutura inválida")

    cpk_size = struct.unpack('<Q', data[8:16])[0]
    if len(data) < 16 + cpk_size:
        raise ValueError("Arquivo truncado")

    cpk_utf = data[16:16 + cpk_size]
    toc_offset, content_offset = _parse_cpk_header_utf(cpk_utf)

    if len(data) < toc_offset + 16:
        raise ValueError("Arquivo truncado")

    toc_magic = data[toc_offset:toc_offset + 4]
    if toc_magic != b'TOC ':
        raise ValueError("Estrutura inválida")

    toc_zero = data[toc_offset + 4:toc_offset + 8]
    if any(z != 0 for z in toc_zero):
        raise ValueError("Estrutura inválida")

    toc_size = struct.unpack('<Q', data[toc_offset + 8:toc_offset + 16])[0]
    if len(data) < toc_offset + 16 + toc_size:
        raise ValueError("Arquivo truncado")

    toc_utf = data[toc_offset + 16:toc_offset + 16 + toc_size]
    results = _parse_toc_utf(toc_utf, content_offset)

    for entry in results:
        if content_offset + entry['tamanho'] > len(data):
            raise ValueError("Arquivo truncado")

    return results


def listar_itoc(fonte: Union[str, pathlib.Path, bytes, BinaryIO]) -> List[Dict[str, Union[str, int]]]:
    """Lista os arquivos de um ITOC de CPK, validando todos os limites lidos."""
    if isinstance(fonte, (str, pathlib.Path)):
        data = pathlib.Path(fonte).read_bytes()
    elif isinstance(fonte, bytes):
        data = fonte
    else:
        data = fonte.read()

    if not isinstance(data, bytes):
        raise ValueError("Fonte CPK inv\u00e1lida")

    # Um UTF vazio \u00e9 um ITOC v\u00e1lido sem entradas e tamb\u00e9m \u00e9 usado
    # pelos validadores para verificar o leitor sem precisar de dados de jogo.
    if data[:4] == b'@UTF':
        rows = _parse_utf(data)
        if not rows:
            return []
        raise ValueError("Cabe\u00e7alho CPK ausente")

    cpk_rows = _parse_utf(_read_packet(data, 0, b'CPK '))
    if not cpk_rows:
        raise ValueError("CPK header vazio")
    cpk = cpk_rows[0]
    itoc_offset = cpk.get('ItocOffset')
    content_offset = cpk.get('ContentOffset')
    align = cpk.get('Align')
    if itoc_offset is None or content_offset is None or align is None:
        raise ValueError("Campos obrigat\u00f3rios ausentes no CPK header")
    if not isinstance(align, int) or align <= 0:
        raise ValueError("Align inv\u00e1lido")

    itoc_rows = _parse_utf(_read_packet(data, int(itoc_offset), b'ITOC'))
    if not itoc_rows:
        raise ValueError("ITOC vazio")
    itoc = itoc_rows[0]
    data_l = itoc.get('DataL')
    data_h = itoc.get('DataH')
    if data_l is None or data_h is None:
        raise ValueError("Blobs DataL/DataH ausentes no ITOC")

    entries: Dict[int, Dict[str, int]] = {}
    for row in list(_parse_utf(data_l)) + list(_parse_utf(data_h)):
        file_id = row.get('ID')
        size = row.get('FileSize')
        extracted = row.get('ExtractSize')
        if file_id is None or size is None or extracted is None:
            raise ValueError("Campos obrigat\u00f3rios ausentes em DataL/DataH")
        if file_id in entries:
            raise ValueError("ID duplicado")
        entries[file_id] = {'FileSize': size, 'ExtractSize': extracted}

    offset = _aligned(int(content_offset), align)
    result: List[Dict[str, Union[str, int]]] = []
    for file_id in sorted(entries):
        entry = entries[file_id]
        size = entry['FileSize']
        if not isinstance(size, int) or size < 0 or offset + size > len(data):
            raise ValueError("Arquivo truncado")
        result.append({
            'nome': f"{file_id:04d}",
            'offset': offset,
            'tamanho': size,
            'tamanho_extraido': entry['ExtractSize'],
        })
        offset += _aligned(size, align)
    return result


def _parse_cpk_header_utf(utf_data: bytes) -> Tuple[int, int]:
    rows = _parse_utf_table(utf_data, expected_cols=2, expected_rows=1, col_types=[6, 6])
    toc_offset, content_offset = rows[0]
    return toc_offset, content_offset


def _parse_toc_utf(utf_data: bytes, content_offset: int) -> List[Dict[str, Union[str, int]]]:
    rows = _parse_utf_table(utf_data, expected_cols=5, expected_rows=None, col_types=[10, 10, 4, 4, 6])
    results = []
    for row in rows:
        dir_name, file_name, file_size, extract_size, _file_offset = row
        results.append({
            'nome': f"{dir_name}/{file_name}",
            'offset': content_offset,
            'tamanho': file_size,
            'tamanho_extraido': extract_size
        })
    return results


def _parse_utf_table(utf_data: bytes, expected_cols: int, expected_rows: Optional[int], col_types: List[int]) -> List[Tuple]:
    if len(utf_data) < 4 or utf_data[0:4] != b'@UTF':
        raise ValueError("cifrad")
    if len(utf_data) < 32:
        raise ValueError("Arquivo truncado")

    num_cols = struct.unpack('>H', utf_data[24:26])[0]
    row_width = struct.unpack('>H', utf_data[26:28])[0]
    num_rows = struct.unpack('>I', utf_data[28:32])[0]

    if num_cols != expected_cols:
        raise ValueError("Estrutura inválida")
    if expected_rows is not None and num_rows != expected_rows:
        raise ValueError("Estrutura inválida")

    schema_start = 32
    for i in range(num_cols):
        col_type = utf_data[schema_start + i * 5] & 0x0F
        if col_type != col_types[i]:
            raise ValueError("Estrutura inválida")

    body_start = schema_start + num_cols * 5
    string_table_start = body_start + num_rows * row_width
    if string_table_start > len(utf_data):
        raise ValueError("Arquivo truncado")

    strings = utf_data[string_table_start:]

    def read_string(offset: int) -> str:
        if offset >= len(strings):
            return ""
        end = strings.find(b'\0', offset)
        if end == -1:
            end = len(strings)
        return strings[offset:end].decode('utf-8')

    rows = []
    for row_idx in range(num_rows):
        row_start = body_start + row_idx * row_width
        if row_start + row_width > len(utf_data):
            raise ValueError("Arquivo truncado")
        ptr = row_start
        row_vals = []
        for col_type in col_types:
            if col_type == 4:
                if ptr + 4 > len(utf_data):
                    raise ValueError("Arquivo truncado")
                val = struct.unpack('>I', utf_data[ptr:ptr + 4])[0]
                ptr += 4
            elif col_type == 6:
                if ptr + 8 > len(utf_data):
                    raise ValueError("Arquivo truncado")
                val = struct.unpack('>Q', utf_data[ptr:ptr + 8])[0]
                ptr += 8
            elif col_type == 10:
                if ptr + 4 > len(utf_data):
                    raise ValueError("Arquivo truncado")
                str_offset = struct.unpack('>I', utf_data[ptr:ptr + 4])[0]
                ptr += 4
                val = read_string(str_offset)
            else:
                raise ValueError("Estrutura inválida")
            row_vals.append(val)
        rows.append(tuple(row_vals))
    return rows
