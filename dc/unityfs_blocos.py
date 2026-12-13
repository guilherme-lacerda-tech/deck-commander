import struct
from pathlib import Path


def _read_cstring(data, pos):
    end = data.find(b"\0", pos)
    if end == -1:
        raise ValueError("String sem terminador nulo")
    s = data[pos:end].decode("utf-8", errors="replace")
    return s, end + 1


def resumir(caminho):
    """Resume a estrutura de um arquivo UnityFS."""
    try:
        data = Path(caminho).read_bytes()
        pos = 0

        magic, pos = _read_cstring(data, pos)
        if magic != "UnityFS":
            raise ValueError("Magic inválido")

        versao, = struct.unpack_from(">I", data, pos)
        pos += 4

        unity_ver, pos = _read_cstring(data, pos)
        unity_rev, pos = _read_cstring(data, pos)

        file_size, compressed_info_size, uncompressed_info_size, flags = (
            struct.unpack_from(">QIII", data, pos)
        )
        pos += 20

        if versao == 7:
            pad = -pos % 16
            pos += pad

        header_len = pos

        compressao = flags & 0x3F
        at_end = bool(flags & 0x80)

        if compressao != 0:
            return {
                "suportado": False,
                "versao": versao,
                "compressao": compressao,
                "blocos": None,
                "arquivos": None,
            }

        if at_end:
            info_offset = file_size - compressed_info_size
        else:
            info_offset = header_len

        if info_offset < 0 or info_offset + compressed_info_size > len(data):
            raise ValueError("Offset de info fora dos limites do arquivo")

        info_data = data[info_offset : info_offset + compressed_info_size]
        if len(info_data) < compressed_info_size or compressed_info_size == 0:
            raise ValueError("Dados de info insuficientes")

        ipos = 16  # GUID (16 bytes)
        num_blocks, = struct.unpack_from(">I", info_data, ipos)
        ipos += 4

        blocos = []
        for _ in range(num_blocks):
            tamanho, comprimido, comp_flags = struct.unpack_from(
                ">IIH", info_data, ipos
            )
            ipos += 10
            blocos.append(
                {
                    "tamanho": tamanho,
                    "comprimido": comprimido,
                    "compressao": comp_flags,
                }
            )

        num_files, = struct.unpack_from(">I", info_data, ipos)
        ipos += 4

        arquivos = []
        total_uncompressed = sum(b["tamanho"] for b in blocos)

        for _ in range(num_files):
            offset, tamanho, file_flags = struct.unpack_from(
                ">QQI", info_data, ipos
            )
            ipos += 20
            nome, ipos = _read_cstring(info_data, ipos)

            if offset + tamanho > total_uncompressed:
                raise ValueError(
                    "Offset/tamanho do arquivo excede capacidade dos blocos"
                )

            arquivos.append(
                {
                    "nome": nome,
                    "offset": offset,
                    "tamanho": tamanho,
                }
            )

        suportado = versao in (6, 7)

        return {
            "suportado": suportado,
            "versao": versao,
            "blocos": blocos,
            "arquivos": arquivos,
        }
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(f"Arquivo UnityFS inválido: {e}") from e
