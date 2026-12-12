import struct
import os

def resumir(caminho: str) -> dict:
    with open(caminho, 'rb') as f:
        # Identificador KTX2 (12 bytes)
        identifier = f.read(12)
        if identifier != b'\xABKTX 20\xBB\r\n\x1A\n':
            raise ValueError("Cabeçalho KTX2 inválido")

        # 9 uint32: vkFormat, typeSize, pixelWidth, pixelHeight, pixelDepth,
        # layerCount, faceCount, levelCount, supercompressionScheme
        data = f.read(36)
        if len(data) < 36:
            raise ValueError("Arquivo truncado")
        (vk_format, type_size, pixel_width, pixel_height, pixel_depth,
         layers, faces, level_count, supercompression_scheme) = struct.unpack('<9I', data)

        # 4 uint32 + 2 uint64: dfdByteOffset, dfdByteLength, kvdByteOffset,
        # kvdByteLength, sgdByteOffset, sgdByteLength
        data = f.read(32)
        if len(data) < 32:
            raise ValueError("Arquivo truncado")
        (dfd_byte_offset, dfd_byte_length, kvd_byte_offset, kvd_byte_length,
         sgd_byte_offset, sgd_byte_length) = struct.unpack('<4I2Q', data)

        header_size = 80  # 12 + 36 + 32

        # Metadado inválido: DFD não pode estar dentro do cabeçalho
        if dfd_byte_offset < header_size:
            raise ValueError("Metadados inválidos")

        # Índice de níveis: levelCount entradas de 3 uint64 (byteOffset, byteLength, uncompressedByteLength)
        level_index_size = level_count * 24
        f.seek(0, os.SEEK_END)
        file_size = f.tell()
        f.seek(header_size)

        if file_size < header_size + level_index_size:
            raise ValueError("Arquivo truncado")

        level_index_data = f.read(level_index_size)
        if len(level_index_data) < level_index_size:
            raise ValueError("Arquivo truncado")

        niveis = []
        for i in range(level_count):
            base = i * 24
            offset = struct.unpack_from('<Q', level_index_data, base)[0]
            tamanho = struct.unpack_from('<Q', level_index_data, base + 8)[0]
            descomprimido = struct.unpack_from('<Q', level_index_data, base + 16)[0]
            niveis.append({
                'offset': int(offset),
                'tamanho': int(tamanho),
                'descomprimido': int(descomprimido)
            })

        # Verifica se os dados dos níveis cabem no arquivo
        for nivel in niveis:
            if nivel['offset'] + nivel['tamanho'] > file_size:
                raise ValueError("Arquivo truncado")

        return {
            'largura': pixel_width,
            'altura': pixel_height,
            'profundidade': pixel_depth,
            'faces': faces,
            'camadas': layers,
            'vk_format': vk_format,
            'supercompressao': supercompression_scheme,
            'niveis': niveis
        }
