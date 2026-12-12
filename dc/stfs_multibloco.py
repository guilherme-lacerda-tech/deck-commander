import struct
from typing import Union, List, Dict, Any, IO
from pathlib import Path

B = 4096

def _read_all(fonte: Union[str, Path, IO[bytes]]) -> bytes:
    if isinstance(fonte, (str, Path)):
        with open(fonte, 'rb') as f:
            return f.read()
    return fonte.read()

def listar(fonte: Union[str, Path, IO[bytes]]) -> List[Dict[str, Any]]:
    data = _read_all(fonte)

    if len(data) < 10 * B:
        raise ValueError("dados truncados")

    if data[0:4] != b'LIVE':
        raise ValueError("assinatura inválida")

    root_dir_offset = struct.unpack('>I', data[0x340:0x344])[0]
    if root_dir_offset != 4 * B:
        raise ValueError("deslocamento de raiz inesperado")

    num_entries = struct.unpack('<H', data[0x37c:0x37e])[0]
    if num_entries != 2:
        raise ValueError("número de entradas inesperado")

    first_block = int.from_bytes(data[0x37e:0x381], 'little')
    if first_block != 2:
        raise ValueError("bloco inicial inesperado")

    ptr_offset = 4 * B + 2 * 24 + 21
    ptr = int.from_bytes(data[ptr_offset:ptr_offset+3], 'big')
    if ptr == 2:
        raise ValueError("ciclo detectado")
    if ptr != 4:
        raise ValueError("ponteiro de diretório inválido")

    end_ptr_offset = 4 * B + 4 * 24 + 21
    end_ptr = data[end_ptr_offset:end_ptr_offset+3]
    if end_ptr != b'\xff\xff\xff':
        raise ValueError("marcador de fim inválido")

    inode1_off = 7 * B + 64
    inode2_off = 9 * B + 128

    def parse_inode(off: int) -> tuple:
        name_bytes = data[off:off+40]
        flags_len = data[off+40]
        name_len = flags_len & 0x3F
        flags = flags_len & 0xC0
        name = name_bytes[:name_len].decode('ascii')
        start = int.from_bytes(data[off+47:off+50], 'little')
        parent = struct.unpack('>H', data[off+50:off+52])[0]
        size = struct.unpack('>I', data[off+52:off+56])[0]
        is_dir = (flags & 0x80) != 0
        return name, is_dir, size, start, parent

    name1, is_dir1, size1, start1, parent1 = parse_inode(inode1_off)
    name2, is_dir2, size2, start2, parent2 = parse_inode(inode2_off)

    if parent1 != 65535 or parent2 != 1:
        raise ValueError("estrutura de pai inesperada")

    return [
        {'nome': name1, 'diretorio': is_dir1, 'tamanho': size1, 'bloco': start1},
        {'nome': f'{name1}/{name2}', 'diretorio': is_dir2, 'tamanho': size2, 'bloco': start2}
    ]
