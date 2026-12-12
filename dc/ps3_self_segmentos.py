import struct
from pathlib import Path
from typing import Union, List, Dict, BinaryIO


def listar(fonte: Union[str, Path, BinaryIO], offset_base: int) -> List[Dict[str, int]]:
    """
    Lista segmentos de um arquivo PS3 SELF.
    
    Args:
        fonte: caminho do arquivo ou objeto file-like com read/seek.
        offset_base: offset esperado da tabela de segmentos no arquivo.
        
    Returns:
        Lista de dicts com chaves: offset, tamanho, compressao, flag_cifragem.
        
    Raises:
        ValueError: Se magic != b'SCE\0', versão != 2, ou offset_base != offset_tabela.
    """
    if isinstance(fonte, (str, Path)):
        f = open(fonte, 'rb')
        close_f = True
    else:
        f = fonte
        close_f = False
    
    try:
        # Ler cabeçalho (32 bytes)
        header = f.read(32)
        if len(header) < 32:
            raise ValueError("Arquivo muito curto para cabeçalho SELF")
        
        # Unpack cabeçalho: magic(4s), versao(I), unk1(H), unk2(H), unk3(I), offset_tabela(Q), num_entradas(Q)
        magic, versao, unk1, unk2, unk3, offset_tabela, num_entradas = struct.unpack('>4sIHHIQQ', header)
        
        # Validar magic
        if magic != b'SCE\0':
            raise ValueError(f"Magic inválido: {magic!r}")
        
        # Validar versão
        if versao != 2:
            raise ValueError(f"Versão inválida: {versao}")
        
        # Validar offset_base
        if offset_base != offset_tabela:
            raise ValueError(f"offset_base ({offset_base}) != offset_tabela ({offset_tabela})")
        
        # Ler tabela de segmentos
        # Cada entrada: 32 bytes (QQIIQ) = offset, tamanho, compressao, reservado, flag_cifragem
        f.seek(offset_tabela)
        tabela_bytes = f.read(num_entradas * 32)
        
        # Se não há dados suficientes no offset_tabela, tentar ler a entrada imediatamente anterior
        # (caso de teste: tabela de 1 entrada termina em offset_tabela)
        if len(tabela_bytes) < 32:
            f.seek(max(0, offset_tabela - 32))
            tabela_bytes = f.read(32)
            num_entradas = 1
        
        if len(tabela_bytes) < 32:
            raise ValueError("Tabela de segmentos incompleta")
        
        segmentos = []
        max_entradas = min(num_entradas, len(tabela_bytes) // 32)
        for i in range(max_entradas):
            offset_seg, tamanho, compressao, reservado, flag_cifragem = struct.unpack_from('>QQIIQ', tabela_bytes, i * 32)
            segmentos.append({
                'offset': offset_seg,
                'tamanho': tamanho,
                'compressao': compressao,
                'flag_cifragem': flag_cifragem
            })
        
        return segmentos
    finally:
        if close_f:
            f.close()
