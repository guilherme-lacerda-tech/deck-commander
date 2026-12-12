"""Porta de entrada dos módulos escritos pelas IAs: só valem em produção com TODOS os oráculos do objetivo passando.

O executor publica critério a critério; um módulo pela metade não pode mudar o comportamento do produto
(11/12/2026: a auditoria publicada só com C1/C2 dava "investigar" onde a regra pede "novo dump"). Os oráculos
são os de specs/objetivos_produto.json (escritos e validados pelo diretor técnico, não pelas IAs).
"""
from __future__ import annotations

import importlib
import json
from functools import lru_cache
from pathlib import Path

SPEC = Path(__file__).resolve().parents[1] / "specs" / "objetivos_produto.json"


class Incompleto(ImportError):
    pass


@lru_cache(maxsize=None)
def _ancoras(modulo: str) -> tuple[str, ...]:
    try:
        objs = json.loads(SPEC.read_text("utf-8"))["objetivos"]
    except (OSError, ValueError, KeyError):
        return ()
    caminho = modulo.replace(".", "/") + ".py"
    return tuple(a for o in objs if o.get("modulo") == caminho for a in o.get("ancoras", []))


@lru_cache(maxsize=None)
def _verificar(modulo: str) -> str | None:
    for i, a in enumerate(_ancoras(modulo)):
        try:
            exec(compile(a, f"<oráculo {modulo} #{i + 1}>", "exec"), {})
        except Exception as e:  # noqa: BLE001 — qualquer falha = módulo incompleto
            return f"oráculo {i + 1} falhou ({type(e).__name__})"
    return None


def carregar(modulo: str):
    """Importa `dc.x`; se algum oráculo do objetivo falhar, levanta Incompleto (um ImportError)."""
    mod = importlib.import_module(modulo)
    erro = _verificar(modulo)
    if erro:
        raise Incompleto(f"{modulo}: {erro}", name=modulo)
    return mod
