"""Conferência por DAT No-Intro/Redump (OE-11-27): original, não está, sem DAT; ZIP pelo CRC sem descompactar."""
import hashlib
import io
import zipfile
import zlib

from dc import dat
from dc.paths import get_paths

ROM = b"conteudo da rom original"


def _dat(sha1, crc, tam):
    return (f'<?xml version="1.0"?><datafile><header><name>Nintendo - NES (No-Intro)</name></header>'
            f'<game name="Jogo (USA)"><rom name="Jogo (USA).nes" size="{tam}" crc="{crc}" sha1="{sha1}"/></game>'
            f'</datafile>').encode()


def test_original_modificado_e_zip(tmp_path):
    p = get_paths(tmp_path / "dc").ensure()
    assert dat.verificar(p, str(tmp_path / "x.nes"))["situacao"] == "sem_dat"
    (p.config / "dats").mkdir()
    (p.config / "dats" / "nes.dat").write_bytes(_dat(hashlib.sha1(ROM).hexdigest(), f"{zlib.crc32(ROM):08x}", len(ROM)))
    orig = tmp_path / "Jogo.nes"; orig.write_bytes(ROM)
    trad = tmp_path / "Jogo (PT-BR).nes"; trad.write_bytes(ROM + b"traduzido")
    r = dat.verificar(p, str(orig))
    assert r["situacao"] == "original" and "Jogo (USA)" in r["detalhe"]
    assert dat.verificar(p, str(trad))["situacao"] == "nao_esta"
    z = tmp_path / "Jogo.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("Jogo.nes", ROM)
    assert dat.verificar(p, str(z))["situacao"] == "original"
    assert dat.verificar(p, str(tmp_path / "Jogo.chd"))["situacao"] in ("erro", "sem_dat")


def test_dat_dentro_de_zip_e_baixar(tmp_path):
    p = get_paths(tmp_path / "dc").ensure()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("Sony - PlayStation 2.dat", _dat("ab" * 20, "00000001", 10))

    class R(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    assert "guardada" in dat.baixar_redump(p, "ps2", abrir=lambda req, timeout: R(buf.getvalue()))
    assert "ab" * 20 in dat.indice(p)["sha1"]
    assert "No-Intro" in dat.baixar_redump(p, "nes")
