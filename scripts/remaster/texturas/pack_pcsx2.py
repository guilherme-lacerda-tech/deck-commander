"""Monta um pack PCSX2 opcional a partir de derivatives auditados.

O comando nunca toca no runtime, na ISO nem em um pack existente.  Os PNGs
mantêm exatamente o nome do dump PCSX2 e são copiados para ``replacements/``.
Assim, remover a pasta publicada é rollback completo.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path

import manifesto


def inside(path: Path, root: Path) -> Path:
    candidate = path.resolve(strict=False)
    try:
        candidate.relative_to(root.resolve(strict=True))
    except ValueError as error:
        raise ValueError(f"caminho fora do staging: {candidate}") from error
    return candidate


def derivative_for(data: dict, path: str) -> dict:
    for item in data["derivatives"]:
        if item["path"] == path:
            if item.get("kind") != "upscaled_texture":
                raise ValueError(f"derivative não é textura upscalada: {path}")
            return item
    raise ValueError(f"derivative não registrado: {path}")


def build(staging: Path, manifest_path: Path, derivatives: list[str], output: Path) -> dict:
    staging = staging.resolve(strict=True)
    output = inside(output, staging)
    if output.exists():
        raise FileExistsError(f"pack já existe: {output}")
    data = manifesto.load_manifest(manifest_path)
    replacements = output / "replacements"
    replacements.mkdir(parents=True)
    entries: list[dict] = []
    for relative in derivatives:
        item = derivative_for(data, relative)
        source = staging / relative
        if not source.is_file() or manifesto.sha256(source) != item["sha256"]:
            raise ValueError(f"derivative ausente ou divergente: {relative}")
        target = replacements / source.name
        if target.exists():
            raise FileExistsError(f"nome de dump duplicado no pack: {target.name}")
        shutil.copyfile(source, target)
        entries.append({
            "derivative": relative,
            "input_path": item["input_path"],
            "file": f"replacements/{target.name}",
            "sha256": manifesto.sha256(target),
            "bytes": target.stat().st_size,
        })
    payload = {"schema": "deck-commander.pcsx2-pack.v1", "entries": entries}
    manifest = output / "PACK_MANIFEST.json"
    temporary = manifest.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, manifest)
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--derivative", action="append", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.staging, args.manifest, args.derivative, args.output), ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
