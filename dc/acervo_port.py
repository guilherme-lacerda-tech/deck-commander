"""Acervo particular -> fila do Commander Port (PS3/PS4).

Depois do /sync: confere a cópia contra o download (tamanho de cada arquivo; o conteúdo já foi verificado
pedaço a pedaço pelo qBittorrent), decide o estado com dc.acervo_ps (escrito pelas IAs) e registra o item em
<acervo>/port_fila.json, que o planejador de port lê. Não abre, não extrai, não decifra nada.
"""
from __future__ import annotations

import json
import time
from pathlib import Path


def _mapa(raiz: Path) -> dict[str, str]:
    raiz = Path(raiz)
    if raiz.is_file():
        return {raiz.name: str(raiz.stat().st_size)}
    return {f.relative_to(raiz).as_posix(): str(f.stat().st_size) for f in sorted(raiz.rglob("*")) if f.is_file()}


def fila_path(roms_root: Path) -> Path:
    return Path(roms_root).expanduser().parent / "acervo" / "port_fila.json"


def registrar(origem: Path, destino: Path, console: str, roms_root: Path, nome: str = "") -> dict:
    from . import acervo_ps
    esperado, atual = _mapa(origem), _mapa(destino)
    if Path(origem).is_file():  # download de um arquivo só: no destino ele fica dentro da pasta do título
        esperado = {k: v for k, v in esperado.items()}
        atual = {Path(k).name: v for k, v in atual.items()}
    conf = acervo_ps.conferir(esperado, atual)
    fmt = acervo_ps.formato(sorted(atual))
    item = {"nome": nome or Path(destino).name, "console": (fmt or {}).get("console") or console,
            "formato": (fmt or {}).get("formato"), "raiz": str(Path(destino) / (fmt or {}).get("raiz", "")),
            "destino": str(destino), "estado": acervo_ps.estado_port((fmt or {}).get("formato"), conf["ok"]),
            "integridade": conf, "arquivos": len(atual), "registrado_em": time.strftime("%Y-%m-%d %H:%M:%S")}
    p = fila_path(roms_root)
    p.parent.mkdir(parents=True, exist_ok=True)
    fila = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    fila = [x for x in fila if x.get("destino") != item["destino"]] + [item]
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(fila, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)
    return item
