import struct
from pathlib import Path


def resumir(caminho, plataforma):
    caminho = Path(caminho)
    with open(caminho, 'rb') as f:
        if plataforma == 'snes':
            return _resumir_snes(f)
        elif plataforma == 'megadrive':
            return _resumir_megadrive(f)
        else:
            raise ValueError("Plataforma não suportada")


def _resumir_snes(f):
    f.seek(0, 2)
    tamanho = f.tell()
    if tamanho < 32768 or (tamanho & (tamanho - 1)) != 0:
        raise ValueError("Tamanho inválido para SNES")
    if tamanho > 16 * 1024 * 1024:
        raise ValueError("Tamanho excede limite de 16MiB")

    f.seek(0x7fc0)
    header = f.read(32)
    if len(header) < 32:
        raise ValueError("Arquivo truncado")

    titulo = header[:21].decode('ascii', errors='ignore').rstrip()
    map_mode = header[21]
    complemento = struct.unpack('<H', header[28:30])[0]
    checksum = struct.unpack('<H', header[30:32])[0]

    if map_mode not in (0x20, 0x30, 0x21, 0x31):
        raise ValueError("Modo de mapeamento inválido")

    f.seek(0)
    soma = 0
    while True:
        chunk = f.read(1024 * 1024)
        if not chunk:
            break
        soma += sum(chunk)
    c = soma & 65535

    valido = (c == checksum) and (complemento == (c ^ 65535))

    return dict(titulo=titulo, checksum=checksum, calculado=c, valido=valido)


def _resumir_megadrive(f):
    f.seek(0, 2)
    tamanho = f.tell()
    if tamanho < 516 or tamanho & 1:
        raise ValueError("Tamanho inválido para Mega Drive")

    f.seek(0x100)
    sega = f.read(4)
    if sega != b'SEGA':
        raise ValueError("Header SEGA não encontrado")

    f.seek(0x150)
    titulo = f.read(48).decode('ascii', errors='ignore').rstrip()

    f.seek(0x18e)
    checksum = struct.unpack('>H', f.read(2))[0]

    f.seek(0x200)
    soma = 0
    while True:
        chunk = f.read(1024 * 1024)
        if not chunk:
            break
        for i in range(0, len(chunk), 2):
            if i + 1 < len(chunk):
                word = struct.unpack('>H', chunk[i:i + 2])[0]
                soma += word
            else:
                raise ValueError("Tamanho ímpar")

    c = soma & 65535

    valido = (c == checksum)

    return dict(titulo=titulo, checksum=checksum, calculado=c, valido=valido)
