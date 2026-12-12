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


def _fallback_estado(formato, integro: bool) -> str:
    if not integro:
        return 'integridade_falhou'
    if formato is None:
        return 'aguardando_analise'
    if formato in ('ps4_pasta', 'ps3_pasta'):
        return 'aguardando_analise_port'
    if formato == 'ps3_iso':
        return 'aguardando_extracao'
    if isinstance(formato, str) and formato.endswith('_pkg'):
        return 'aguardando_componentes'
    return 'aguardando_analise'


def _fallback_formato(validos: list[str]) -> dict | None:
    eboot_dict = {}
    param_dict = {}
    for p in validos:
        p_lower = p.lower()
        if p_lower == 'eboot.bin':
            eboot_dict[''] = ''
        elif p_lower.endswith('/eboot.bin'):
            prefix = p[:-10]
            eboot_dict[prefix.lower()] = prefix
        if p_lower == 'sce_sys/param.sfo':
            param_dict[''] = ''
        elif p_lower.endswith('/sce_sys/param.sfo'):
            prefix = p[:-len('/sce_sys/param.sfo')]
            param_dict[prefix.lower()] = prefix
    common = set(eboot_dict.keys()) & set(param_dict.keys())
    if common:
        chosen = sorted(common)[0]
        return {'console': 'ps4', 'formato': 'ps4_pasta', 'raiz': eboot_dict[chosen]}
    for p in validos:
        p_lower = p.lower()
        if p_lower == 'ps3_game/usrdir/eboot.bin':
            return {'console': 'ps3', 'formato': 'ps3_pasta', 'raiz': ''}
        elif p_lower.endswith('/ps3_game/usrdir/eboot.bin'):
            prefix = p[:-len('/ps3_game/usrdir/eboot.bin')]
            return {'console': 'ps3', 'formato': 'ps3_pasta', 'raiz': prefix}
    pkg_paths = [p for p in validos if p.lower().endswith('.pkg')]
    if pkg_paths:
        first_pkg = sorted(pkg_paths)[0]
        first_lower = first_pkg.lower()
        if 'cusa' in first_lower:
            return {'console': 'ps4', 'formato': 'ps4_pkg', 'raiz': first_pkg}
        if any(k in first_lower for k in ['npub', 'npeb', 'bles', 'bces', 'blus', 'bcus']):
            return {'console': 'ps3', 'formato': 'ps3_pkg', 'raiz': first_pkg}
        return None
    iso_paths = [
        p for p in sorted(validos)
        if p.lower().endswith('.iso') and any(k in p.lower() for k in ['ps3', 'bles', 'blus', 'bces', 'bcus'])
    ]
    if iso_paths:
        return {'console': 'ps3', 'formato': 'ps3_iso', 'raiz': iso_paths[0]}
    return None


def avaliar_candidato_port(arquivos: list[str] = None, integro: bool = True, **kwargs) -> dict:
    # aliases de compatibilidade
    if arquivos is None:
        for _k in ("caminhos", "paths", "lista"):
            if _k in kwargs:
                arquivos = kwargs.pop(_k)
                break
    if "integridade" in kwargs:
        integro = kwargs.pop("integridade")
    if "ok" in kwargs:
        integro = kwargs.pop("ok")
    # normaliza lista
    if arquivos is None:
        lista = []
    elif isinstance(arquivos, (str, Path)):
        lista = [arquivos]
    else:
        try:
            lista = list(arquivos)
        except TypeError:
            lista = []
    validos = []
    for _p in lista:
        if _p is None:
            continue
        if isinstance(_p, bytes):
            try:
                _p = _p.decode()
            except Exception:
                continue
        elif isinstance(_p, Path):
            _p = str(_p)
        elif not isinstance(_p, str):
            if hasattr(_p, "__fspath__"):
                try:
                    _p = str(_p.__fspath__())
                except Exception:
                    continue
            else:
                continue
        _p = _p.strip()
        if not _p:
            continue
        _p = _p.replace("\\", "/")
        while _p.startswith("./"):
            _p = _p[2:]
        if _p:
            validos.append(_p)
    integro_bool = bool(integro)
    # importa acervo_ps se disponível
    acervo_ps = None
    try:
        from . import acervo_ps as _mod
        acervo_ps = _mod
    except Exception:
        try:
            from dc import acervo_ps as _mod2  # type: ignore
            acervo_ps = _mod2
        except Exception:
            acervo_ps = None
    if acervo_ps is None:
        fmt = _fallback_formato(validos) if validos else None
        if not fmt:
            return {"console": None, "formato": None, "estado": _fallback_estado(None, integro_bool)}
        return {"console": fmt.get("console"), "formato": fmt.get("formato"), "estado": _fallback_estado(fmt.get("formato"), integro_bool)}
    if not validos:
        try:
            estado = acervo_ps.estado_port(None, integro_bool)
        except Exception:
            estado = _fallback_estado(None, integro_bool)
        return {"console": None, "formato": None, "estado": estado}
    try:
        fmt = acervo_ps.formato(validos)
    except Exception:
        fmt = None
    if not fmt:
        try:
            estado = acervo_ps.estado_port(None, integro_bool)
        except Exception:
            estado = _fallback_estado(None, integro_bool)
        return {"console": None, "formato": None, "estado": estado}
    formato_val = fmt.get("formato")
    try:
        estado = acervo_ps.estado_port(formato_val, integro_bool)
    except Exception:
        estado = _fallback_estado(formato_val, integro_bool)
    return {"console": fmt.get("console"), "formato": formato_val, "estado": estado}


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
