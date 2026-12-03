import importlib.util
from pathlib import Path

import pytest


SCRIPT = Path(__file__).parents[2] / "scripts" / "remaster" / "texturas" / "manifesto.py"
SPEC = importlib.util.spec_from_file_location("manifesto_texturas", SCRIPT)
assert SPEC and SPEC.loader
manifesto = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(manifesto)


def test_manifesto_preserva_origem_e_detecta_alteracao(tmp_path):
    staging = tmp_path / "staging"
    source = staging / "source" / "gow1.iso"
    asset = staging / "extract" / "navio.png"
    source.parent.mkdir(parents=True)
    asset.parent.mkdir(parents=True)
    source.write_bytes(b"iso-original")
    asset.write_bytes(b"texture-original")
    output = staging / "manifest.json"

    manifesto.create_manifest(staging, source, output)
    data = manifesto.add_asset(output, staging, asset, "texture", "cenário navio")

    assert data["source"]["path"] == "source/gow1.iso"
    assert data["derivatives"] == []
    assert manifesto.verify(output, staging) == []
    asset.write_bytes(b"texture-alterada")
    assert manifesto.verify(output, staging) == ["hash divergente: extract/navio.png"]


def test_manifesto_recusa_ativo_fora_do_staging(tmp_path):
    staging = tmp_path / "staging"
    source = staging / "source.iso"
    outside = tmp_path / "fora.png"
    staging.mkdir()
    source.write_bytes(b"iso")
    outside.write_bytes(b"fora")
    output = staging / "manifest.json"
    manifesto.create_manifest(staging, source, output)

    with pytest.raises(ValueError, match="fora do staging"):
        manifesto.add_asset(output, staging, outside, "texture", "inválido")
