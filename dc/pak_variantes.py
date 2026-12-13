import struct as s
import hashlib
from pathlib import Path
import types

try:
    from . import pak_indice
except ImportError:
    pak_indice = types.ModuleType('pak_indice')
    pak_indice.listar = lambda *a, **k: (_ for _ in ()).throw(NotImplementedError("pak_indice not available"))

_MAX_INDEX_SIZE = 32 * 1024 * 1024
_FOOTER_SIZES = {'8A': 189, '8B': 221, '9': 222}
_MAGIC = 0x5a6f12e1

def _find_footer(buf: bytes):
    candidates = []
    for tag, fsz in _FOOTER_SIZES.items():
        if len(buf) < fsz:
            continue
        start = len(buf) - fsz
        magic_off = start + 17
        ver_off = start + 21
        if magic_off + 4 > len(buf) or ver_off + 4 > len(buf):
            continue
        magic = s.unpack('<I', buf[magic_off:magic_off+4])[0]
        if magic != _MAGIC:
            continue
        ver = s.unpack('<I', buf[ver_off:ver_off+4])[0]
        if (tag in ('8A', '8B') and ver == 8) or (tag == '9' and ver == 9):
            candidates.append((tag, start))
    if len(candidates) != 1:
        raise ValueError("Footer ambíguo ou não encontrado")
    return candidates[0]

def resumir(caminho: Path) -> dict:
    caminho = Path(caminho)
    with caminho.open('rb') as f:
        f.seek(0, 2)
        fsize = f.tell()
        if fsize < 189:
            raise ValueError("Arquivo menor que footer mínimo")
        read_size = min(222, fsize)
        f.seek(fsize - read_size)
        tail = f.read(read_size)

    variante, fstart_in_tail = _find_footer(tail)
    fsz = _FOOTER_SIZES[variante]
    footer = tail[fstart_in_tail:]
    footer_file_start = fsize - read_size + fstart_in_tail

    enc = bool(footer[16])
    magic, ver, offset, size = s.unpack('<IIQQ', footer[17:41])
    sha1_footer = footer[41:61]
    frozen = bool(footer[61]) if ver == 9 else False

    if size <= 0 or size > _MAX_INDEX_SIZE:
        raise ValueError("Tamanho do índice inválido")
    index_end = offset + size
    if index_end > footer_file_start:
        raise ValueError("Índice invade footer ou além do arquivo")

    if enc or frozen:
        return {
            'variante': variante,
            'versao': ver,
            'congelado': frozen,
            'cifrada': enc,
            'offset': offset,
            'tamanho': size,
            'suportado': False,
            'nomes': None,
            'mount': None
        }

    with caminho.open('rb') as f:
        f.seek(offset)
        index_data = f.read(size)
    if hashlib.sha1(index_data).digest() != sha1_footer:
        raise ValueError("SHA1 do índice não corresponde")

    info = pak_indice.listar(caminho)
    return {
        'variante': variante,
        'versao': ver,
        'congelado': frozen,
        'cifrada': enc,
        'offset': offset,
        'tamanho': size,
        'suportado': True,
        'nomes': info['nomes'],
        'mount': info['mount']
    }
