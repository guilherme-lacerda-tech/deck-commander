"""Builds experimentais no Gaming Mode: coleção "COMMANDER — TESTES EXPERIMENTAIS" (roda no Deck).

Cada build do Codex (e cada variante aprovada pelo Commander Remaster) vira um atalho da Steam que chama um
lançador próprio em ~/Games/Commander-Remaster/<port>/<variante>.sh. O lançador só define variáveis de ambiente e
entra na pasta do build: o build original nunca é alterado. Atalho criado pelo plugin do Decky (mesma fila dos
demais atalhos do Commander); a coleção é mantida pelo collections.json (dc/tabs.py).

Rollback = `remover`: tira o atalho (fila de remoção do plugin) e apaga só o lançador/perfil daquela variante.
Histórico de instalações em <data>/experimentais.json (fonte única para web, app e relatório).
"""
from __future__ import annotations

import json
import re
import shlex
import sys
import time
from pathlib import Path

from .deck_experimental import COLECAO

RAIZ = Path.home() / "Games" / "Commander-Remaster"


def _arq(paths) -> Path:
    return Path(paths.data) / "experimentais.json"


def lista(paths) -> dict:
    try:
        return json.loads(_arq(paths).read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def _gravar(paths, d: dict) -> None:
    f = _arq(paths)
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
    tmp.replace(f)


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60] or "x"


ENV_OK = re.compile(r"^[A-Z_][A-Z0-9_]{0,63}$")


def lancador(build: dict, env: dict, raiz: Path = RAIZ) -> str:
    """Script bash do lançador: cd na pasta do build + env da variante + MangoHud com log. Sem eval de texto livre."""
    pasta = str(build.get("cwd") or build["caminho_deck"])
    if not pasta.startswith("/home/deck/") or ".." in pasta.split("/"):
        raise ValueError("build precisa estar em /home/deck")
    comando = build["comando"]
    partes = shlex.split(comando) if isinstance(comando, str) else list(comando)
    if not partes:
        raise ValueError("comando vazio")
    linhas = ["#!/bin/bash", "# gerado pelo Deck Commander (dc.experimental) — o build original não é alterado",
              f"cd {shlex.quote(pasta)} || exit 1"]
    for k, v in sorted(env.items()):
        if not ENV_OK.match(k):
            raise ValueError(f"variável inválida: {k}")
        linhas.append(f"export {k}={shlex.quote(str(v))}")
    linhas.append("export MANGOHUD=1")
    linhas.append('exec ' + " ".join(shlex.quote(p) for p in partes) + ' "$@"')
    return "\n".join(linhas) + "\n"


def instalar(paths, pedido: dict, enqueue=None) -> dict:
    """pedido: {port, jogo, variante, build:{caminho_deck, comando, cwd?}, env:{}, medicao?}. Idempotente."""
    from . import plugin_bridge
    port, var = _slug(pedido["port"]), _slug(pedido.get("variante") or "original")
    pasta = RAIZ / port
    pasta.mkdir(parents=True, exist_ok=True)
    script = pasta / f"{var}.sh"
    script.write_text(lancador(pedido["build"], pedido.get("env") or {}), "utf-8")
    script.chmod(0o755)
    gid = f"dcexp-{port}-{var}"
    nome = f"{pedido.get('jogo') or port} [{'original' if var == 'original' else 'Remaster ' + var}]"
    (enqueue or plugin_bridge.enqueue)(paths, [{"AppName": nome, "exe": f'"{script}"', "StartDir": f'"{pedido["build"].get("cwd") or pedido["build"]["caminho_deck"]}/"',
                                                "LaunchOptions": gid}], with_art=False)
    d = lista(paths)
    d[gid] = {"port": port, "variante": var, "nome": nome, "script": str(script), "env": pedido.get("env") or {},
              "medicao": pedido.get("medicao"), "instalado": time.time(), "colecao": COLECAO}
    _gravar(paths, d)
    return d[gid]


def remover(paths, gid: str) -> bool:
    """Rollback: atalho sai pela fila do plugin; lançador apagado; build original intocado."""
    from . import plugin_bridge
    d = lista(paths)
    e = d.pop(gid, None)
    if e is None:
        return False
    done = {}
    try:
        done = json.loads((Path(paths.data) / "plugin-done.json").read_text("utf-8"))
    except (OSError, ValueError):
        pass
    appid = (done.get(gid) or {}).get("appid")
    plugin_bridge.marcar_removido(paths, gid, [appid] if appid else [], motivo="rollback experimental")
    s = Path(e["script"])
    if s.is_file() and RAIZ in s.parents:
        s.unlink()
    _gravar(paths, d)
    return True


def appids_colecao(data_dir: Path) -> list[int]:
    """AppIDs dos atalhos experimentais já criados pelo plugin (para collections.json)."""
    try:
        exp = json.loads((Path(data_dir) / "experimentais.json").read_text("utf-8"))
        done = json.loads((Path(data_dir) / "plugin-done.json").read_text("utf-8"))
    except (OSError, ValueError):
        return []
    return sorted({int(done[g]["appid"]) for g in exp if (done.get(g) or {}).get("appid")})


def main(argv: list[str]) -> int:
    from .paths import get_paths
    paths = get_paths().ensure()
    if argv[:1] == ["instalar"]:
        print(json.dumps(instalar(paths, json.loads(sys.stdin.read() if len(argv) < 2 else argv[1])), ensure_ascii=False))
        return 0
    if argv[:1] == ["remover"] and len(argv) == 2:
        print(json.dumps({"removido": remover(paths, argv[1])}))
        return 0
    if argv[:1] == ["listar"]:
        print(json.dumps(lista(paths), ensure_ascii=False, indent=1))
        return 0
    print("uso: python3 -m dc.experimental instalar|remover <gid>|listar", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
