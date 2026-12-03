"""Executa upscale auditável em um ativo aprovado do staging.

Não aceita UI, normal maps nem arquivos fora do manifesto. O processamento
externo é isolado; a saída, os hashes, os parâmetros e o log entram no mesmo
manifesto somente após o arquivo de saída existir e passar por verificação.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import manifesto

ALLOWED_KINDS = {"texture"}


def approved_asset(data: dict, relative_path: str) -> dict:
    for asset in data["assets"]:
        if asset["path"] == relative_path:
            if asset["kind"] not in ALLOWED_KINDS:
                raise ValueError(f"tipo não autorizado para upscale automático: {asset['kind']}")
            return asset
    raise ValueError(f"ativo não registrado no manifesto: {relative_path}")


def planned_path_in_staging(path: Path, staging: Path) -> Path:
    """Valida destino ainda inexistente sem criar diretórios fora do staging."""
    candidate = path.resolve(strict=False)
    root = staging.resolve(strict=True)
    try:
        candidate.relative_to(root)
    except ValueError as error:
        raise ValueError(f"arquivo fora do staging: {candidate}") from error
    return candidate


def run(
    staging: Path,
    manifest_path: Path,
    asset_path: str,
    executable: Path,
    model: str,
    tile: int,
    scale: int,
    gpu_id: int,
    output_directory: Path,
    log_path: Path,
) -> dict:
    if tile < 32:
        raise ValueError("tile deve ser >= 32")
    if scale != 4:
        raise ValueError("o piloto só aprova escala 4x")
    if gpu_id < 0:
        raise ValueError("gpu_id deve ser >= 0")
    data = manifesto.load_manifest(manifest_path)
    asset = approved_asset(data, asset_path)
    source = staging / asset_path
    if not source.is_file() or manifesto.sha256(source) != asset["sha256"]:
        raise ValueError("ativo de entrada ausente ou divergente do manifesto")
    output_directory = planned_path_in_staging(output_directory, staging)
    log_path = planned_path_in_staging(log_path, staging)
    if not executable.is_file():
        raise FileNotFoundError(f"executável ausente: {executable}")

    output_directory.mkdir(parents=True, exist_ok=True)
    output = output_directory / f"{source.stem}.png"
    if output.exists():
        raise FileExistsError(f"saída já existe: {output}")
    command = [
        str(executable),
        "-i",
        str(source),
        "-o",
        str(output),
        "-s",
        str(scale),
        "-t",
        str(tile),
        "-m",
        str(executable.parent / "models"),
        "-g",
        str(gpu_id),
        "-n",
        model,
        "-f",
        "png",
        "-v",
    ]
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(
        "$ " + " ".join(command) + "\n\nstdout:\n" + result.stdout + "\nstderr:\n" + result.stderr,
        encoding="utf-8",
    )
    if result.returncode != 0:
        raise RuntimeError(f"Real-ESRGAN falhou; consultar {log_path}")
    if not output.is_file():
        raise RuntimeError("Real-ESRGAN não produziu a saída esperada")

    derivative = manifesto.record(output, staging, "upscaled_texture", asset["label"])
    derivative.update(
        {
            "input_path": asset_path,
            "input_sha256": asset["sha256"],
            "tool": "realesrgan-ncnn-vulkan",
            "tool_sha256": manifesto.sha256(executable),
            "model": model,
            "scale": scale,
            "tile": tile,
            "gpu_id": gpu_id,
            "seed": "not-applicable:ncnn-deterministic",
            "log": manifesto.relative_to_staging(log_path, staging),
            "created_at_utc": datetime.now(UTC).isoformat(),
        }
    )
    data["derivatives"].append(derivative)
    manifesto.atomic_json(manifest_path, data)
    return derivative


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--staging", type=Path, required=True)
    cli.add_argument("--manifest", type=Path, required=True)
    cli.add_argument("--asset", required=True, help="caminho relativo do ativo no staging")
    cli.add_argument("--executable", type=Path, required=True)
    cli.add_argument("--output-directory", type=Path, required=True)
    cli.add_argument("--log", type=Path, required=True)
    cli.add_argument("--model", default="realesrgan-x4plus")
    cli.add_argument("--tile", type=int, default=256)
    cli.add_argument("--scale", type=int, default=4)
    cli.add_argument("--gpu-id", type=int, default=1, help="RTX 3050 do Acer")
    return cli


def main() -> int:
    args = parser().parse_args()
    result = run(
        args.staging.resolve(strict=True),
        args.manifest,
        args.asset,
        args.executable,
        args.model,
        args.tile,
        args.scale,
        args.gpu_id,
        args.output_directory,
        args.log,
    )
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
