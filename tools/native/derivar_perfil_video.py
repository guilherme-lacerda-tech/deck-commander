"""Deriva perfil portátil de masters já processados, sem repetir super-resolução.

Uso:
  <venv>/python tools/native/derivar_perfil_video.py <saida-tv> <saida-deck> [--limite N]

Lê o cache do perfil de origem, confirma seus hashes e recodifica uma vez cada
MP4 distinto para 1067x800. Referências PSS/PSW de conteúdo igual compartilham
o mesmo artefato derivado. Isto permanece em staging: não altera o runtime.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg

VERSAO = "1"
# H.264 yuv420p exige largura/altura pares. 1066x800 preserva 4:3 na tela
# 1280x800 sem a falha de codificação que 1067x800 causaria.
PERFIL_DECK = "1066x800"


def _sha256(arquivo: Path) -> str:
    digest = hashlib.sha256()
    with arquivo.open("rb") as origem:
        for bloco in iter(lambda: origem.read(1024 * 1024), b""):
            digest.update(bloco)
    return digest.hexdigest()


def _arquivo_seguro(raiz: Path, nome: str) -> Path:
    if not isinstance(nome, str) or Path(nome).name != nome:
        raise ValueError("nome de artefato inseguro")
    arquivo = (raiz / nome).resolve()
    if raiz.resolve() not in arquivo.parents or not arquivo.is_file():
        raise ValueError("artefato de origem ausente ou fora do staging")
    return arquivo


def _gravar(arquivo: Path, dados: dict) -> None:
    temporario = arquivo.with_suffix(".tmp")
    temporario.write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n", "utf-8")
    temporario.replace(arquivo)


def derivar(origem: Path, destino: Path, *, limite: int = 0) -> dict:
    origem, destino = Path(origem).resolve(), Path(destino).resolve()
    entradas = json.loads((origem / "cache.json").read_text("utf-8"))
    if not isinstance(entradas, dict):
        raise ValueError("cache de origem inválido")
    destino.mkdir(parents=True, exist_ok=True)
    cache_arquivo = destino / "cache.json"
    cache = json.loads(cache_arquivo.read_text("utf-8")) if cache_arquivo.exists() else {}
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    feitos = 0
    por_chave: dict[str, str] = {
        item["chave"]: nome for nome, item in cache.items()
        if isinstance(item, dict) and isinstance(item.get("chave"), str)
    }
    for referencia, item in sorted(entradas.items()):
        if not isinstance(item, dict):
            raise ValueError("entrada de cache inválida")
        fonte = _arquivo_seguro(origem, item.get("arquivo"))
        hash_origem = _sha256(fonte)
        if hash_origem != item.get("sha256_saida"):
            raise ValueError(f"hash divergente na origem: {referencia}")
        chave = f"{hash_origem}|derivar-deck-v{VERSAO}|{PERFIL_DECK}"
        anterior = por_chave.get(chave)
        if anterior and (destino / cache[anterior].get("arquivo", "")).is_file():
            cache[referencia] = {**cache[anterior], "reaproveitado_de": anterior}
            _gravar(cache_arquivo, cache)
            continue
        nome_saida = f"{fonte.stem}.deck.mp4"
        saida = destino / nome_saida
        parcial = saida.with_suffix(".parcial.mp4")
        resultado = subprocess.run(
            [ffmpeg, "-v", "error", "-y", "-i", str(fonte), "-vf", "scale=1066:800:flags=lanczos,setsar=1",
             "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", str(parcial)],
            capture_output=True, text=True,
        )
        if resultado.returncode:
            parcial.unlink(missing_ok=True)
            raise RuntimeError(f"falha ao derivar {fonte.name}: {resultado.stderr[-500:]}")
        parcial.replace(saida)
        cache[referencia] = {
            "chave": chave, "arquivo": nome_saida, "sha256_saida": _sha256(saida),
            "entrada": item.get("saida"), "saida": PERFIL_DECK,
            "derivado_de": fonte.name,
        }
        por_chave[chave] = referencia
        _gravar(cache_arquivo, cache)
        feitos += 1
        print(f"{referencia}: {fonte.name} -> {nome_saida}", flush=True)
        if limite and feitos >= limite:
            break
    return {"referencias": len(cache), "artefatos_novos": feitos, "perfil": PERFIL_DECK}


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        raise SystemExit(__doc__)
    limite = int(argv[argv.index("--limite") + 1]) if "--limite" in argv else 0
    print(json.dumps(derivar(Path(argv[0]), Path(argv[1]), limite=limite), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
