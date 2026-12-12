import struct
import pathlib


def resumir(caminho: pathlib.Path) -> dict:
    """
    Lê arquivo KTX2 e retorna dicionário com largura, altura, profundidade, faces,
    camadas, vk_format, supercompressao, niveis.
    """
    with open(caminho, 'rb') as f:
        data = f.read()

    if len(data) < 12:
        raise ValueError("Arquivo truncado ou inválido")

    magic = data[:12]
    expected_magic = bytes.fromhex('AB4B5458203230BB0D0A1A0A')
    if magic != expected_magic:
        raise ValueError("Metadados inválidos: magic number KTX2 não encontrado")

    offset = 12

    try:
        # 9 uint32: vkFormat, typeSize, pixelWidth, pixelHeight, pixelDepth,
        # layerCount, faceCount, levelCount, supercompressionScheme
        header_9i = struct.unpack_from('<9I', data, offset)
        offset += 36
        
        vk_format = header_9i[0]
        width = header_9i[2]
        height = header_9i[3]
        depth = header_9i[4]
        num_layers = header_9i[5]
        num_faces = header_9i[6]
        num_mip_levels = header_9i[7]
        supercompression = header_9i[8]
        
        # Skip 4 uint32 + 2 uint64 (32 bytes) - key-value data size etc.
        if offset + 32 > len(data):
            raise ValueError("Arquivo truncado: metadados incompletos")
        offset += 32
        
    except struct.error:
        raise ValueError("Arquivo truncado ou metadados inválidos")

    if width <= 0 or height <= 0:
        raise ValueError("Metadados inválidos: largura ou altura inválida")
    if num_faces < 1:
        raise ValueError("Metadados inválidos: número de faces inválido")
    if num_mip_levels < 1:
        raise ValueError("Metadados inválidos: número de níveis de mip inválido")

    levels = []
    for i in range(num_mip_levels):
        level_offset = offset + i * 24
        if level_offset + 24 > len(data):
            raise ValueError("Arquivo truncado: níveis incompletos")
        try:
            level_offset_val, level_size, level_uncompressed_size = struct.unpack_from('<3Q', data, level_offset)
        except struct.error:
            raise ValueError("Arquivo truncado ou metadados inválidos")
        if level_offset_val < 0 or level_size < 0 or level_uncompressed_size < 0:
            raise ValueError("Metadados inválidos: valores de nível inválidos")
        levels.append({
            'offset': level_offset_val,
            'tamanho': level_size,
            'descomprimido': level_uncompressed_size
        })

    for level in levels:
        if level['offset'] + level['tamanho'] > len(data):
            raise ValueError("Arquivo truncado: nível excede tamanho do arquivo")

    return {
        'largura': width,
        'altura': height,
        'profundidade': depth,
        'faces': num_faces,
        'camadas': num_layers,
        'vk_format': vk_format,
        'supercompressao': supercompression,
        'niveis': levels
    }
