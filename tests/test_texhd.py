# Rascunho gerado pela IA local (qwen2.5-coder:7b), corrigido: usar tmp_path e um falso Real-ESRGAN que escreve a saída.
import types
from pathlib import Path

import pytest
pytest.importorskip("PIL", reason="processamento de texturas requer Pillow")
from PIL import Image

import dc.texhd as texhd


def _raiz(monkeypatch, tmp_path):
    monkeypatch.setattr(texhd, "RAIZ", tmp_path)
    (tmp_path / "g" / "orig").mkdir(parents=True)
    return tmp_path / "g"


def _falso_esrgan(cmd, **kw):
    ent, sai = Path(cmd[cmd.index("-i") + 1]), Path(cmd[cmd.index("-o") + 1])
    for f in ent.glob("*.png"):
        with Image.open(f) as im:
            Image.new("RGB", (im.width * 4, im.height * 4), (200, 100, 50)).save(sai / f.name)
    return types.SimpleNamespace(returncode=0, stderr=b"")


def test_textura_pequena_amplia_sem_ia(monkeypatch, tmp_path):
    g = _raiz(monkeypatch, tmp_path)
    Image.new("RGBA", (4, 4), (255, 0, 0, 255)).save(g / "orig" / "a.png")
    r = texhd.aumentar("g", 2, "m")
    assert r["simples"] == 1 and r["ia"] == 0
    assert Image.open(g / "hd" / "a.png").size == (8, 8)


def test_ia_mantem_transparencia_original(monkeypatch, tmp_path):
    g = _raiz(monkeypatch, tmp_path)
    im = Image.new("RGBA", (16, 16), (255, 255, 255, 255))
    for x in range(8):
        for y in range(16):
            im.putpixel((x, y), (0, 0, 0, 0))
    im.save(g / "orig" / "b.png")
    monkeypatch.setattr(texhd.subprocess, "run", _falso_esrgan)
    r = texhd.aumentar("g", 2, "m")
    hd = Image.open(g / "hd" / "b.png")
    assert r["ia"] == 1 and hd.size == (32, 32) and hd.mode == "RGBA"
    assert hd.getpixel((2, 16))[3] < 30 and hd.getpixel((29, 16))[3] > 220


def test_nao_refaz_o_que_ja_foi_feito_e_estado(monkeypatch, tmp_path):
    g = _raiz(monkeypatch, tmp_path)
    Image.new("RGBA", (4, 4)).save(g / "orig" / "a.png")
    texhd.aumentar("g", 2, "m")
    assert texhd.aumentar("g", 2, "m")["pendentes"] == 0
    assert texhd.estado() == {"g": {"orig": 1, "hd": 1}}


def test_sombra_pontilhada_vira_translucida():
    pytest.importorskip("numpy", reason="suavização de sombras requer numpy")
    from PIL import Image
    from dc.texhd import sombra_suave

    def arte(sombra):
        im = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
        for x in range(8, 56):
            for y in range(4, 12):
                im.putpixel((x, y), (120, 90, 60, 255))
            for y in range(12, 22):
                if sombra(x, y):
                    im.putpixel((x, y), (0, 0, 0, 255))
        return im

    orig = arte(lambda x, y: (x + y) % 2 == 0)
    novo = sombra_suave(orig, orig.resize((128, 64), Image.NEAREST))
    assert novo is not None
    assert 60 < novo.getpixel((64, 33))[3] < 200 and novo.getpixel((64, 33))[:3] == (0, 0, 0)
    assert novo.getpixel((64, 16)) == (120, 90, 60, 255)  # a arte não muda
    contorno = arte(lambda x, y: y == 12)
    assert sombra_suave(contorno, contorno) is None  # contorno simples não é pontilhado


def test_textura_nao_potencia_de_2_ganha_versao_preenchida(tmp_path):
    pytest.importorskip("numpy", reason="suavização de sombras requer numpy")
    from PIL import Image
    from dc.texhd import _para_pacote
    Image.new("RGB", (64, 24), (10, 200, 10)).save(tmp_path / "o.png")
    Image.new("RGB", (128, 48), (10, 200, 10)).save(tmp_path / "h.png")
    assert _para_pacote(tmp_path / "o.png", tmp_path / "h.png", tmp_path / "d.png")
    with Image.open(tmp_path / "d.pot.png") as pot:
        assert pot.size == (128, 64) and pot.getpixel((0, 40))[3] == 255 and pot.getpixel((0, 56))[3] == 0
    assert not _para_pacote(tmp_path / "o.png", tmp_path / "h.png", tmp_path / "d.png")
