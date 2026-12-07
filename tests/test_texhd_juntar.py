import pytest
pytest.importorskip("PIL", reason="processamento de texturas requer Pillow")
from PIL import Image

from dc.texhd import _juntar


def test_alfa_da_ia_nao_escurece_a_cor():
    orig = Image.new("RGBA", (16, 16), (100, 150, 50, 128))
    ia = Image.new("RGBA", (64, 64), (100, 150, 50, 255))
    for x in range(0, 64, 2):
        for y in range(64):
            ia.putpixel((x, y), (100, 150, 50, 0))  # a IA zera o alfa em pontos soltos
    r = _juntar(orig, ia, 2)
    assert r.size == (32, 32) and r.mode == "RGBA"
    assert r.getpixel((10, 10)) == (100, 150, 50, 128)
