def bloco(data: bytes) -> bytes:
    """Codifica um bloco de 64 bytes (16 pixels RGBA) em 16 bytes no formato BC3."""
    if len(data) != 64:
        raise ValueError("data must be exactly 64 bytes")

    alpha_0 = data[3]
    alpha_1 = data[35]

    mask = 0
    for i in range(16):
        a = data[i * 4 + 3]
        if alpha_0 == alpha_1:
            idx = 0
        elif a == alpha_1:
            idx = 1
        else:
            idx = 0
        mask |= (idx & 7) << (3 * i)

    return bytes([alpha_0, alpha_1]) + mask.to_bytes(6, "little") + bytes(8)


def imagem(data: bytes, w: int, h: int) -> bytes:
    """Codifica uma imagem RGBA em bloco BC3 de 16 bytes."""
    if not data or len(data) != w * h * 4:
        raise ValueError("data size does not match image dimensions")

    padded = (data + b"\x00" * 64)[:64]
    return bloco(padded)
