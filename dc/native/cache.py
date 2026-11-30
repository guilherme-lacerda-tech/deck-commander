"""Cache imutável de transformações do Commander Remaster."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ..arquivo_json import gravar, ler


def hash_entrada(entrada: bytes | bytearray | Path) -> str:
    """Retorna SHA-256 do conteúdo, nunca do nome ou caminho de entrada."""
    digest = hashlib.sha256()
    if isinstance(entrada, (bytes, bytearray)):
        digest.update(entrada)
    else:
        with Path(entrada).open("rb") as arquivo:
            for bloco in iter(lambda: arquivo.read(1024 * 1024), b""):
                digest.update(bloco)
    return digest.hexdigest()


def chave(entrada: bytes | bytearray | Path, ferramenta: str, versao: str, perfil: str) -> str:
    """Identidade determinística: conteúdo + ferramenta + versão + perfil."""
    if not all(isinstance(valor, str) and valor for valor in (ferramenta, versao, perfil)):
        raise ValueError("ferramenta, versão e perfil são obrigatórios")
    material = {
        "entrada_sha256": hash_entrada(entrada),
        "ferramenta": ferramenta,
        "versao": versao,
        "perfil": perfil,
    }
    codificado = json.dumps(material, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(codificado).hexdigest()


def _arquivo(paths, identificador: str) -> Path:
    if len(identificador) != 64 or any(char not in "0123456789abcdef" for char in identificador):
        raise ValueError("chave de cache inválida")
    return paths.state / "native/cache" / f"{identificador}.json"


def obter(paths, identificador: str) -> dict | None:
    """Lê resultado previamente confirmado; não executa ferramenta alguma."""
    arquivo = _arquivo(paths, identificador)
    return ler(arquivo, None) if arquivo.is_file() else None


def guardar(paths, identificador: str, resultado: dict) -> Path:
    """Persiste resultado serializável de forma atômica, indexado pela chave completa."""
    if not isinstance(resultado, dict):
        raise TypeError("resultado de cache deve ser um objeto")
    arquivo = _arquivo(paths, identificador)
    gravar(arquivo, resultado)
    return arquivo
