import struct
import lzma
from pathlib import Path
from typing import Union, BinaryIO, List, Dict

def _read_all(arquivo: Union[Path, BinaryIO]) -> bytes:
    if isinstance(arquivo, Path):
        with open(arquivo, 'rb') as f:
            return f.read()
    pos = arquivo.tell()
    data = arquivo.read()
    arquivo.seek(pos)
    return data

def _parse_header(data: bytes) -> tuple:
    if len(data) < 32 or not data.startswith(b'PSAR'):
        raise ValueError("Formato inválido: não é um PSAR")
    magic, version, comp_type, offset_dados, tam_entrada, qtd, tam_descomp, flags = struct.unpack('>4sI4sIIIII', data[:32])
    if version != 0x10004:
        raise ValueError("Versão não suportada")
    if comp_type != b'lzma':
        raise ValueError("Compressão não suportada")
    return offset_dados, tam_entrada, qtd

def _parse_entries(data: bytes, entry_start: int, qtd: int, entry_size: int) -> List[dict]:
    entries = []
    for i in range(qtd):
        off = entry_start + i * entry_size
        if off + entry_size > len(data):
            break
        entry_data = data[off:off + entry_size]
        name16, idx, tam_bytes, off_bytes = struct.unpack('>16sI5s5s', entry_data)
        tam = int.from_bytes(tam_bytes, 'big')
        offset = int.from_bytes(off_bytes, 'big')
        entries.append({'idx': idx, 'tam': tam, 'offset': offset})
    return entries

def _parse_names(data: bytes, offset_dados: int) -> List[str]:
    if offset_dados < 2:
        return []
    names_len = data[offset_dados - 2]
    names_start = offset_dados
    names_end = names_start + names_len
    if names_end > len(data):
        names_end = len(data)
    names_section = data[names_start:names_end]
    parts = names_section.split(b'\n')
    names = [p.split(b'\x00')[0].decode('utf-8', errors='ignore') for p in parts]
    return [n for n in names if n]

def _get_file_entries(entries: List[dict], data_start: int) -> List[dict]:
    file_entries = [e for e in entries if e['offset'] >= data_start]
    file_entries.sort(key=lambda e: e['offset'])
    return file_entries

def _match_names_to_entries(names: List[str], file_entries: List[dict]) -> List[dict]:
    matched = []
    for name, entry in zip(names, file_entries):
        matched.append({'nome': name, 'tamanho': entry['tam'], 'suportado': True, '_entry': entry})
    return matched

def _find_entry_for_member(matched: List[dict], membro: str) -> dict:
    for m in matched:
        if m['nome'] == membro:
            return m
    raise ValueError("Arquivo não encontrado")

def _get_comp_data_range(data: bytes, entry: dict, all_file_entries: List[dict]) -> tuple:
    start = entry['_entry']['offset']
    idx = all_file_entries.index(entry['_entry'])
    if idx + 1 < len(all_file_entries):
        end = all_file_entries[idx + 1]['offset']
    else:
        end = len(data)
    return start, end

def listar(arquivo: Union[Path, BinaryIO]) -> List[Dict]:
    data = _read_all(arquivo)
    offset_dados, tam_entrada, qtd = _parse_header(data)
    entries = _parse_entries(data, 32, qtd, tam_entrada)
    names = _parse_names(data, offset_dados)
    data_start = offset_dados + len(b''.join(n.encode() + b'\n' for n in names))  # approximate, but we have names_len from parsing
    # Actually data_start = offset_dados + names_len (from size table)
    # We'll recompute names_len from parsed names? Better to get exact names_len from size table.
    # Since _parse_names consumes names_len, we can return it. Let's adjust.
    # For simplicity, we know names section ends at offset_dados + names_len.
    # We'll parse names_len again.
    names_len = data[offset_dados - 2] if offset_dados >= 2 else 0
    data_start = offset_dados + names_len
    file_entries = _get_file_entries(entries, data_start)
    matched = _match_names_to_entries(names, file_entries)
    return [{'nome': m['nome'], 'tamanho': m['tamanho'], 'suportado': m['suportado']} for m in matched]

def extrair(arquivo: Union[Path, BinaryIO], membro: str, destino: Union[Path, BinaryIO]) -> None:
    data = _read_all(arquivo)
    offset_dados, tam_entrada, qtd = _parse_header(data)
    entries = _parse_entries(data, 32, qtd, tam_entrada)
    names_len = data[offset_dados - 2] if offset_dados >= 2 else 0
    names = _parse_names(data, offset_dados)
    data_start = offset_dados + names_len
    file_entries = _get_file_entries(entries, data_start)
    matched = _match_names_to_entries(names, file_entries)
    target = _find_entry_for_member(matched, membro)
    start, end = _get_comp_data_range(data, target, file_entries)
    comp_data = data[start:end]
    try:
        decompressed = lzma.decompress(comp_data, format=lzma.FORMAT_ALONE)
    except Exception:
        raise ValueError("Dados LZMA inválidos")
    if isinstance(destino, Path):
        if destino.exists():
            raise FileExistsError("Destino já existe")
        with open(destino, 'wb') as f:
            f.write(decompressed)
    else:
        destino.write(decompressed)
