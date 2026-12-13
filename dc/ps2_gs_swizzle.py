"""Conversão de blocos de textura do Graphics Synthesizer para ordem linear."""

_BT32 = ((0, 1, 4, 5, 16, 17, 20, 21), (2, 3, 6, 7, 18, 19, 22, 23),
         (8, 9, 12, 13, 24, 25, 28, 29), (10, 11, 14, 15, 26, 27, 30, 31))
_CT32 = ((0, 1, 4, 5, 8, 9, 12, 13), (2, 3, 6, 7, 10, 11, 14, 15),
         (16, 17, 20, 21, 24, 25, 28, 29), (18, 19, 22, 23, 26, 27, 30, 31),
         (32, 33, 36, 37, 40, 41, 44, 45), (34, 35, 38, 39, 42, 43, 46, 47),
         (48, 49, 52, 53, 56, 57, 60, 61), (50, 51, 54, 55, 58, 59, 62, 63))
_BT4 = ((0, 2, 8, 10), (1, 3, 9, 11), (4, 6, 12, 14), (5, 7, 13, 15),
        (16, 18, 24, 26), (17, 19, 25, 27), (20, 22, 28, 30), (21, 23, 29, 31))
_C4 = ((0, 8, 32, 40, 64, 72, 96, 104, 2, 10, 34, 42, 66, 74, 98, 106, 4, 12, 36, 44, 68, 76, 100, 108, 6, 14, 38, 46, 70, 78, 102, 110),
       (16, 24, 48, 56, 80, 88, 112, 120, 18, 26, 50, 58, 82, 90, 114, 122, 20, 28, 52, 60, 84, 92, 116, 124, 22, 30, 54, 62, 86, 94, 118, 126),
       (65, 73, 97, 105, 1, 9, 33, 41, 67, 75, 99, 107, 3, 11, 35, 43, 69, 77, 101, 109, 5, 13, 37, 45, 71, 79, 103, 111, 7, 15, 39, 47),
       (81, 89, 113, 121, 17, 25, 49, 57, 83, 91, 115, 123, 19, 27, 51, 59, 85, 93, 117, 125, 21, 29, 53, 61, 87, 95, 119, 127, 23, 31, 55, 63),
       (192, 200, 224, 232, 128, 136, 160, 168, 194, 202, 226, 234, 130, 138, 162, 170, 196, 204, 228, 236, 132, 140, 164, 172, 198, 206, 230, 238, 134, 142, 166, 174),
       (208, 216, 240, 248, 144, 152, 176, 184, 210, 218, 242, 250, 146, 154, 178, 186, 212, 220, 244, 252, 148, 156, 180, 188, 210, 218, 242, 250, 146, 154, 178, 186),
       (129, 137, 161, 169, 193, 201, 225, 233, 131, 139, 163, 171, 195, 203, 227, 235, 133, 141, 165, 173, 197, 205, 229, 237, 135, 143, 167, 175, 199, 207, 231, 239),
       (145, 153, 177, 185, 209, 217, 241, 249, 147, 155, 179, 187, 211, 219, 243, 251, 149, 157, 181, 189, 209, 217, 241, 249, 147, 155, 179, 187, 211, 219, 243, 251))
_CT4 = _C4 + tuple(tuple(valor + 256 for valor in linha) for linha in _C4)
_BT8 = _BT32
_C8 = ((0, 4, 16, 20, 32, 36, 48, 52, 2, 6, 18, 22, 34, 38, 50, 54),
       (8, 12, 24, 28, 40, 44, 56, 60, 10, 14, 26, 30, 42, 46, 58, 62),
       (33, 37, 49, 53, 1, 5, 17, 21, 35, 39, 51, 55, 3, 7, 19, 23),
       (41, 45, 57, 61, 9, 13, 25, 29, 43, 47, 59, 63, 11, 15, 27, 31),
       (96, 100, 112, 116, 64, 68, 80, 84, 98, 102, 114, 118, 66, 70, 82, 86),
       (104, 108, 120, 124, 72, 76, 88, 92, 106, 110, 122, 126, 74, 78, 90, 94),
       (65, 69, 81, 85, 97, 101, 113, 117, 67, 71, 83, 87, 99, 103, 115, 119),
       (73, 77, 89, 93, 105, 109, 121, 125, 75, 79, 91, 95, 107, 111, 123, 127))
_CT8 = _C8 + tuple(tuple(valor + 128 for valor in linha) for linha in _C8)


def deswizzle(data: bytes, width: int, height: int, fmt: str) -> bytes:
    """Retorna pixels GS em ordem linear, um byte por pixel em PSMT4."""
    configuracoes = {
        "PSMCT32": (64, 32, 4),
        "PSMT8": (128, 64, 1),
        "PSMT4": (128, 128, 0.5),
    }
    if fmt not in configuracoes:
        raise ValueError("Formato GS não suportado")
    bloco_w, bloco_h, bytes_por_pixel = configuracoes[fmt]
    if width <= 0 or height <= 0 or width % bloco_w or height % bloco_h:
        raise ValueError("Dimensões incompatíveis com as páginas do GS")
    esperado = width * height * bytes_por_pixel
    if len(data) != int(esperado):
        raise ValueError("Tamanho dos dados incompatível")

    if fmt == "PSMCT32":
        saida = bytearray(len(data))
        bw = width // 64
        for y in range(height):
            for x in range(width):
                pagina = (y // 32) * bw + x // 64
                bloco = _BT32[(y % 32) // 8][(x % 64) // 8]
                pixel = _CT32[y % 8][x % 8]
                origem = ((pagina * 32 + bloco) * 64 + pixel) * 4
                destino = (y * width + x) * 4
                saida[destino:destino + 4] = data[origem:origem + 4]
        return bytes(saida)

    if fmt == "PSMT8":
        saida = bytearray(width * height)
        bw = width // 64
        for y in range(height):
            for x in range(width):
                pagina = (y // 64) * (bw // 2) + x // 128
                bloco = _BT8[(y % 64) // 16][(x % 128) // 16]
                origem = (pagina * 32 + bloco) * 256 + _CT8[y % 16][x % 16]
                saida[y * width + x] = data[origem]
        return bytes(saida)

    saida = bytearray(width * height)
    bw = width // 64
    for y in range(height):
        for x in range(width):
            pagina = (y // 128) * (bw // 2) + x // 128
            bloco = _BT4[(y % 128) // 16][(x % 128) // 32]
            nibble = (pagina * 32 + bloco) * 512 + _CT4[y % 16][x % 32]
            valor = data[nibble >> 1]
            saida[y * width + x] = (valor >> 4) if nibble & 1 else (valor & 15)
    return bytes(saida)
