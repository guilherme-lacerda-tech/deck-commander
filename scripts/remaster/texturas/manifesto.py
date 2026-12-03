"""Cria e verifica manifestos imutáveis do staging de texturas GoW1.

O script não conhece nem altera a ISO, o runtime ou o pack publicado. Ele
somente inventaria arquivos já copiados para o staging e impede caminhos fora
dele. Assim, toda inferência futura tem uma cadeia de origem verificável.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCHEMA = "deck-commander.remaster-textures.v1"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def relative_to_staging(path: Path, staging: Path) -> str:
    resolved_path = path.resolve(strict=True)
    resolved_staging = staging.resolve(strict=True)
    try:
        return resolved_path.relative_to(resolved_staging).as_posix()
    except ValueError as error:
        raise ValueError(f"arquivo fora do staging: {resolved_path}") from error


def record(path: Path, staging: Path, kind: str, label: str) -> dict[str, str | int]:
    return {
        "kind": kind,
        "label": label,
        "path": relative_to_staging(path, staging),
        "sha256": sha256(path),
        "bytes": path.stat().st_size,
    }


def atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def create_manifest(staging: Path, source: Path, output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(f"manifesto já existe: {output}")
    manifest = {
        "schema": SCHEMA,
        "created_at_utc": datetime.now(UTC).isoformat(),
        "source": record(source, staging, "source_iso", "ISO autorizada copiada"),
        "assets": [],
        "derivatives": [],
    }
    atomic_json(output, manifest)
    return manifest


def load_manifest(path: Path) -> dict[str, Any]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if (
        manifest.get("schema") != SCHEMA
        or not isinstance(manifest.get("assets"), list)
        or not isinstance(manifest.get("derivatives"), list)
    ):
        raise ValueError("manifesto incompatível")
    return manifest


def add_asset(manifest_path: Path, staging: Path, asset: Path, kind: str, label: str) -> dict[str, Any]:
    manifest = load_manifest(manifest_path)
    item = record(asset, staging, kind, label)
    if any(existing["path"] == item["path"] for existing in manifest["assets"]):
        raise ValueError(f"ativo já registrado: {item['path']}")
    manifest["assets"].append(item)
    manifest["assets"].sort(key=lambda existing: str(existing["path"]))
    atomic_json(manifest_path, manifest)
    return manifest


def verify(manifest_path: Path, staging: Path) -> list[str]:
    manifest = load_manifest(manifest_path)
    errors: list[str] = []
    for entry in [manifest["source"], *manifest["assets"], *manifest["derivatives"]]:
        target = staging / str(entry["path"])
        if not target.is_file():
            errors.append(f"ausente: {entry['path']}")
        elif target.stat().st_size != entry["bytes"]:
            errors.append(f"tamanho divergente: {entry['path']}")
        elif sha256(target) != entry["sha256"]:
            errors.append(f"hash divergente: {entry['path']}")
    return errors


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--staging", type=Path, required=True)
    commands = cli.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init")
    init.add_argument("--source", type=Path, required=True)
    init.add_argument("--manifest", type=Path, required=True)
    add = commands.add_parser("add")
    add.add_argument("--manifest", type=Path, required=True)
    add.add_argument("--asset", type=Path, required=True)
    add.add_argument("--kind", required=True, choices=("texture", "ui", "normal", "audio", "model", "reference"))
    add.add_argument("--label", required=True)
    check = commands.add_parser("verify")
    check.add_argument("--manifest", type=Path, required=True)
    return cli


def main() -> int:
    args = parser().parse_args()
    staging = args.staging.resolve(strict=True)
    if args.command == "init":
        create_manifest(staging, args.source, args.manifest)
        return 0
    if args.command == "add":
        add_asset(args.manifest, staging, args.asset, args.kind, args.label)
        return 0
    errors = verify(args.manifest, staging)
    if errors:
        print("\n".join(errors))
        return 1
    print("MANIFEST_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
