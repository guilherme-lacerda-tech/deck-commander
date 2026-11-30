"""Instalação local e reversível de builds nativas já verificadas.

Não baixa pacote, não toca em versões oficiais e não executa o port. A chamada
que de fato instala deve ocorrer apenas após a certificação e a escolha do dono.
"""
from __future__ import annotations

import hashlib
import re
import shutil
import tempfile
from pathlib import Path

from .. import copia_saves, plugin_bridge
from ..arquivo_json import gravar, ler


def _slug(texto: str) -> str:
    valor = re.sub(r"[^a-z0-9-]+", "-", texto.casefold()).strip("-")
    if not valor:
        raise ValueError("identificador de port inválido")
    return valor


def _manifesto(pacote: Path) -> list[tuple[str, Path]]:
    arquivo = pacote / "MANIFESTO.txt"
    if not arquivo.is_file():
        raise ValueError("pacote incompleto: falta MANIFESTO.txt")
    itens = []
    for linha in arquivo.read_text("utf-8").splitlines():
        encontrado = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?(.+)", linha.strip())
        if not encontrado:
            continue
        relativo = Path(encontrado.group(2))
        if relativo.is_absolute() or ".." in relativo.parts:
            raise ValueError("MANIFESTO contém caminho inseguro")
        itens.append((encontrado.group(1).lower(), relativo))
    if not itens:
        raise ValueError("MANIFESTO não contém hashes SHA-256")
    return itens


def conferir_pacote(pacote: Path) -> list[str]:
    """Confere cada arquivo declarado; arquivos extras não são executados por aqui."""
    pacote = Path(pacote)
    conferidos = []
    for esperado, relativo in _manifesto(pacote):
        origem = pacote / relativo
        if not origem.is_file():
            raise ValueError(f"arquivo do MANIFESTO ausente: {relativo}")
        atual = hashlib.sha256(origem.read_bytes()).hexdigest()
        if atual != esperado:
            raise ValueError(f"hash divergente: {relativo}")
        conferidos.append(relativo.as_posix())
    return conferidos


def _registro(paths) -> Path:
    return paths.state / "native/instalacoes.json"


def instalar(paths, pacote: Path, port_id: str, titulo: str, executavel: str, *, home: Path | None = None,
             enfileirar=plugin_bridge.enqueue) -> dict:
    """Copia atomicamente para uma pasta exclusiva e pede um atalho ao plugin.

    ``executavel`` é relativo ao pacote e deve estar listado no manifesto.
    """
    pacote = Path(pacote); nome = _slug(port_id); home = Path.home() if home is None else Path(home)
    conferidos = conferir_pacote(pacote)
    relativo = Path(executavel)
    if relativo.as_posix() not in conferidos:
        raise ValueError("executável precisa constar no MANIFESTO")
    destino = home / "Applications" / f"{nome}-commander"
    if destino.exists():
        raise ValueError("instalação Commander já existe; use rollback antes de reinstalar")
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporario = Path(tempfile.mkdtemp(prefix=f".{nome}-", dir=destino.parent))
    try:
        for _, arquivo in _manifesto(pacote):
            alvo = temporario / arquivo
            alvo.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(pacote / arquivo, alvo)
        shutil.copy2(pacote / "MANIFESTO.txt", temporario / "MANIFESTO.txt")
        (temporario / "saves").mkdir(exist_ok=True)  # isolado: nunca sobrescreve save oficial/emulador
        temporario.replace(destino)
    except Exception:
        shutil.rmtree(temporario, ignore_errors=True)
        raise
    game_id = f"native-{nome}"
    atalho = {"AppName": titulo, "exe": f'"{destino / relativo}"', "StartDir": f'"{destino}"', "LaunchOptions": game_id}
    adicionados = enfileirar(paths, [atalho], with_art=True)
    dados = ler(_registro(paths), {})
    dados[game_id] = {"port_id": nome, "titulo": titulo, "pasta": str(destino), "saves": str(destino / "saves"),
                      "atalho_pendente": bool(adicionados), "manifesto": conferidos}
    gravar(_registro(paths), dados)
    return dados[game_id] | {"game_id": game_id}


def guardar_saves(paths, game_id: str) -> Path | None:
    """Envia só a pasta de saves do port ao Time Machine existente."""
    registro = ler(_registro(paths), {}).get(game_id)
    if not registro:
        raise ValueError("instalação nativa desconhecida")
    pasta = Path(registro["saves"])
    arquivos = [{"origem": str(f), "destino": f"native/{f.name}"} for f in pasta.rglob("*") if f.is_file()]
    return copia_saves.guardar(paths, game_id, listar=lambda _gid: arquivos)


def rollback(paths, game_id: str, *, home: Path | None = None) -> bool:
    """Remove somente a pasta Commander registrada e solicita remover seu atalho."""
    dados = ler(_registro(paths), {}); registro = dados.get(game_id)
    if not registro:
        return False
    home = Path.home() if home is None else Path(home)
    alvo = Path(registro["pasta"]); permitido = (home / "Applications").resolve()
    if permitido not in alvo.resolve().parents or not alvo.name.endswith("-commander"):
        raise ValueError("destino de rollback inseguro")
    # O atalho/registro pode ter sobrevivido à remoção manual da pasta. Nesse
    # caso o rollback ainda precisa limpar apenas seus próprios metadados.
    if alvo.exists():
        shutil.rmtree(alvo)
    plugin_bridge.marcar_removido(paths, game_id, motivo="rollback de port nativo")
    dados.pop(game_id); gravar(_registro(paths), dados)
    return True
