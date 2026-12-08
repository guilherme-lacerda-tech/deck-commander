import struct
from pathlib import Path

def ler(path: Path) -> dict:
    data = path.read_bytes()
    
    if len(data) < 32:
        raise ValueError("Arquivo muito pequeno para conter cabeçalho SCE.")
    
    if data[:4] != b'SCE\x00':
        raise ValueError("Magic bytes inválidas. Esperado 'SCE\\0'.")
    
    try:
        versao, flags, tipo, metadata_offset, header_len, data_len = struct.unpack('>IHHIQQ', data[4:32])
    except struct.error:
        raise ValueError("Falha ao decodificar cabeçalho binário.")
    
    file_size = len(data)
    
    if header_len < 32:
        raise ValueError("header_len deve ser >= 32.")
    if header_len > file_size:
        raise ValueError("header_len excede tamanho do arquivo.")
    if data_len > file_size - header_len:
        raise ValueError("data_len excede espaço disponível após o cabeçalho.")
    if metadata_offset > header_len:
        raise ValueError("metadata_offset deve ser <= header_len.")
    
    return {
        'versao': versao,
        'flags': flags,
        'tipo': tipo,
        'metadata_offset': metadata_offset,
        'header_len': header_len,
        'data_len': data_len,
        'estado': 'payload_nao_analisado'
    }
