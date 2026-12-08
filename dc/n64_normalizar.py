import os
import struct
import hashlib
import shutil
from pathlib import Path
from typing import Dict, Union

def normalizar(caminho: Union[str, Path], destino: Union[str, Path]) -> Dict:
    """
    Normaliza um arquivo .n64 (ou variante z64/v64) para o formato padrão.
    
    Parâmetros:
        caminho (str|Path): Caminho do arquivo de entrada.
        destino (str|Path): Caminho do arquivo de saída.
    
    Retorna:
        dict: {'formato': 'z64'|'v64'|'n64', 'bytes': int, 'sha256': str}
    
    Levanta:
        ValueError: Se o arquivo for inválido, truncado ou tiver tamanho inválido.
        FileExistsError: Se o arquivo de destino já existir.
    """
    
    # Validação inicial dos caminhos
    src_path = Path(caminho)
    dst_path = Path(destino)
    
    if not src_path.exists():
        raise ValueError(f"Arquivo de origem não encontrado: {src_path}")
    
    # Verificação de existência do destino (FileExistsError)
    if dst_path.exists():
        raise FileExistsError(f"Destino já existe: {dst_path}")
    
    # Leitura do cabeçalho para validação básica e detecção de formato
    # Leitura segura: apenas 4 bytes no início
    try:
        with open(src_path, 'rb') as f:
            # Leitura limitada para evitar leitura de arquivo inteiro gigante sem necessidade
            header = f.read(4)
            if len(header) < 4:
                raise ValueError("Arquivo truncado ou vazio.")
    except IOError as e:
        raise ValueError(f"Erro ao abrir arquivo de origem: {e}")

    # Identificação do formato baseada no magic number (big-endian)
    # z64: 80371240
    # v64: 37804012
    # n64: 40123780
    
    magic = int.from_bytes(header, byteorder='big')
    
    if magic == 0x80371240:
        formato = 'z64'
        n = 1
    elif magic == 0x37804012:
        formato = 'v64'
        n = 2
    elif magic == 0x40123780:
        formato = 'n64'
        n = 4
    else:
        raise ValueError(f"Magic number inválido: {hex(magic)}. Formato não suportado.")

    # Validação do tamanho do arquivo
    # Exige tamanho >= 64 e múltiplo de 4
    try:
        file_size = src_path.stat().st_size
    except OSError:
        raise ValueError("Não foi possível obter o tamanho do arquivo.")

    if file_size < 64:
        raise ValueError(f"Tamanho do arquivo insuficiente: {file_size} bytes (mínimo 64).")
    
    if file_size % 4 != 0:
        raise ValueError(f"Tamanho do arquivo não é múltiplo de 4: {file_size}.")

    # Cálculo do número de blocos
    num_blocks = file_size // 4
    if num_blocks > 100000:
        raise ValueError(f"Arquivo excessivamente grande: {num_blocks} blocos (limite 100000).")

    # Preparação do caminho de saída temporário para evitar sobrescrita parcial em falha
    dst_tmp = dst_path.with_suffix('.tmp')
    
    try:
        # Abertura do arquivo de destino
        with open(dst_tmp, 'wb') as f_out:
            # Processamento por streaming de blocos
            # Leitura de blocos de 1 MiB (ou menos se o arquivo for menor)
            block_size = 1024 * 1024 # 1 MiB
            
            offset = 0
            total_bytes_read = 0
            
            while offset < file_size:
                # Determinar tamanho do próximo bloco de leitura
                remaining = file_size - offset
                read_size = min(block_size, remaining)
                
                # Leitura segura do bloco
                with open(src_path, 'rb') as f_in:
                    f_in.seek(offset)
                    data_chunk = f_in.read(read_size)
                
                if len(data_chunk) != read_size:
                    raise ValueError(f"Erro de leitura no offset {offset}. Arquivo truncado.")
                
                # Processamento do bloco
                # O bloco deve ter tamanho múltiplo de 'n' para poder ser invertido corretamente
                # Como lemos em blocos de 1MiB (múltiplo de 4), e n é 1, 2 ou 4,
                # o tamanho do chunk será sempre múltiplo de n.
                
                # Dividir o chunk em sub-blocos de tamanho 'n'
                # Nota: A lógica de "inverta cada grupo 4" para n64 significa reverter bytes dentro de cada grupo de 4.
                # Para z64 (n=1): inverter cada byte (não faz nada visível, mas mantém ordem).
                # Para v64 (n=2): inverter pares de bytes (swap byte 0 e 1, 2 e 3...).
                # Para n64 (n=4): inverter grupos de 4 bytes (swap 0-3, 4-7...).
                
                processed_data = bytearray()
                
                # Iterar sobre o chunk com passo 'n'
                for i in range(0, len(data_chunk), n):
                    sub_block = data_chunk[i:i+n]
                    # Inverter a ordem dos bytes dentro do sub-bloco
                    sub_block_reversed = sub_block[::-1]
                    processed_data.extend(sub_block_reversed)
                
                # Escrever o processado
                f_out.write(processed_data)
                
                offset += read_size
                total_bytes_read += read_size

        # Verificação final do tamanho escrito
        if dst_tmp.stat().st_size != file_size:
            raise ValueError("Falha na escrita: tamanho do arquivo de saída não corresponde ao esperado.")

        # Renomear para o destino final
        dst_tmp.rename(dst_path)

    except Exception as e:
        # Limpeza em caso de falha
        if dst_tmp.exists():
            dst_tmp.unlink()
        raise ValueError(f"Erro durante o processamento: {e}")

    # Cálculo do SHA256 do arquivo de saída
    sha256_hash = hashlib.sha256()
    with open(dst_path, 'rb') as f:
        # Leitura em blocos para não carregar tudo na memória se for grande
        for chunk in iter(lambda: f.read(8192), b""):
            sha256_hash.update(chunk)
    
    return {
        'formato': formato,
        'bytes': file_size,
        'sha256': sha256_hash.hexdigest()
    }
