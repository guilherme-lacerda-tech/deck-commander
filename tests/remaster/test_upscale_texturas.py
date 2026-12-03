import importlib.util
from pathlib import Path

import pytest


ROOT = Path(__file__).parents[2]
MANIFEST_SCRIPT = ROOT / "scripts" / "remaster" / "texturas" / "manifesto.py"
UPSCALE_SCRIPT = ROOT / "scripts" / "remaster" / "texturas" / "upscale.py"
MANIFEST_SPEC = importlib.util.spec_from_file_location("manifesto", MANIFEST_SCRIPT)
assert MANIFEST_SPEC and MANIFEST_SPEC.loader
manifesto = importlib.util.module_from_spec(MANIFEST_SPEC)
MANIFEST_SPEC.loader.exec_module(manifesto)

import sys

sys.modules["manifesto"] = manifesto
UPSCALE_SPEC = importlib.util.spec_from_file_location("upscale", UPSCALE_SCRIPT)
assert UPSCALE_SPEC and UPSCALE_SPEC.loader
upscale = importlib.util.module_from_spec(UPSCALE_SPEC)
UPSCALE_SPEC.loader.exec_module(upscale)


def create_registered_asset(tmp_path, kind="texture"):
    staging = tmp_path / "staging"
    source = staging / "source.iso"
    asset = staging / "extract" / "asset.png"
    source.parent.mkdir(parents=True)
    asset.parent.mkdir(parents=True)
    source.write_bytes(b"iso")
    asset.write_bytes(b"image")
    manifest_path = staging / "manifest.json"
    manifesto.create_manifest(staging, source, manifest_path)
    manifesto.add_asset(manifest_path, staging, asset, kind, "asset")
    return staging, manifest_path


def test_upscale_recusa_ui_sem_executar(tmp_path):
    staging, manifest_path = create_registered_asset(tmp_path, "ui")

    with pytest.raises(ValueError, match="tipo não autorizado"):
        upscale.run(
            staging,
            manifest_path,
            "extract/asset.png",
            staging / "missing.exe",
            "realesrgan-x4plus",
            256,
            4,
            1,
            staging / "derived",
            staging / "logs" / "asset.log",
        )


def test_upscale_recusa_entrada_nao_listada(tmp_path):
    staging, manifest_path = create_registered_asset(tmp_path)

    with pytest.raises(ValueError, match="não registrado"):
        upscale.run(
            staging,
            manifest_path,
            "extract/outro.png",
            staging / "missing.exe",
            "realesrgan-x4plus",
            256,
            4,
            1,
            staging / "derived",
            staging / "logs" / "asset.log",
        )


def test_upscale_recusa_destino_fora_do_staging(tmp_path):
    staging, manifest_path = create_registered_asset(tmp_path)

    with pytest.raises(ValueError, match="fora do staging"):
        upscale.run(
            staging,
            manifest_path,
            "extract/asset.png",
            staging / "missing.exe",
            "realesrgan-x4plus",
            256,
            4,
            1,
            tmp_path / "fora",
            staging / "logs" / "asset.log",
        )
