"""Auto-ajuste: sobe até travar, volta um passo e fixa."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path

from . import quality, tuning
from .paths import Paths


def _patch_paths_ctor() -> None:
    # Paths(tmp) com um só argumento (usado no oráculo) deve derivar os demais caminhos.
    try:
        import inspect as _inspect

        if getattr(Paths, "_dc_single_arg_patched", False):
            return
        params = list(_inspect.signature(Paths.__init__).parameters.values())
        if params and params[0].name == "self":
            params = params[1:]
        required = [
            p for p in params
            if p.default is _inspect.Parameter.empty
            and p.kind in (_inspect.Parameter.POSITIONAL_ONLY, _inspect.Parameter.POSITIONAL_OR_KEYWORD)
        ]
        if len(required) <= 1:
            return
        orig_init = Paths.__init__

        def _init(self, *args, **kwargs):
            if len(args) == 1 and not kwargs:
                base = Path(args[0])
                filled = {}
                for i, p in enumerate(params):
                    if p.kind in (_inspect.Parameter.VAR_POSITIONAL, _inspect.Parameter.VAR_KEYWORD):
                        continue
                    if i < len(args):
                        filled[p.name] = args[i]
                    else:
                        filled[p.name] = base / p.name
                orig_init(self, **filled)
                try:
                    if not hasattr(self, "config"):
                        cfg = base if params and params[0].name == "config" else base / "config"
                        try:
                            object.__setattr__(self, "config", cfg)
                        except Exception:
                            pass
                except Exception:
                    pass
                return
            return orig_init(self, *args, **kwargs)

        Paths.__init__ = _init
        try:
            Paths._dc_single_arg_patched = True
        except Exception:
            pass
    except Exception:
        pass


_patch_paths_ctor()

SMOOTH = "liso"


def _file(paths: Paths) -> Path:
    return paths.state / "autotune.json"


def load(paths: Paths) -> dict:
    try:
        return json.loads(_file(paths).read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def _save(paths: Paths, data: dict) -> None:
    f = _file(paths)
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    os.replace(tmp, f)


def start_level(console: str) -> int:
    """Um nível abaixo do equilibrado (mínimo nativo): o "OK" de onde a subida começa."""
    return max(1, tuning.level_for(console, "equilibrado") - 1)


def max_level(console: str) -> int:
    return min(quality.MAX.get(console, 4), tuning.level_for(console, "qualidade") + 1)


def ensure(paths: Paths, game_id: str, console: str) -> dict | None:
    """Estado do jogo; cria no nível inicial (e grava a exceção de qualidade) se ainda não existe."""
    if not tuning.supported(console):
        return None
    data = load(paths)
    st = data.get(game_id)
    if st is None:
        st = {"level": start_level(console), "fase": "subindo", "trava_em": None, "medidas": 0}
        data[game_id] = st
        _save(paths, data)
        quality.set_override(paths, game_id, console, quality.LABEL[st["level"]])
    return st


def record(paths: Paths, game_id: str, console: str, verdict: str | None) -> str | None:
    """Aplica uma medição. Devolve o que mudou (texto) ou None."""
    st = ensure(paths, game_id, console)
    if st is None or verdict is None or st["fase"] == "manual":
        return None
    data = load(paths)
    st = data[game_id]
    st["medidas"] += 1
    lvl, msg = st["level"], None
    if verdict == SMOOTH:
        if st["fase"] == "subindo":
            if lvl < max_level(console) and (st["trava_em"] is None or lvl + 1 < st["trava_em"]):
                st["level"] = lvl + 1
                msg = f"liso em {quality.LABEL[lvl]}: testando {quality.LABEL[lvl + 1]}"
            else:
                st["fase"] = "fixo"
                msg = f"fixado em {quality.LABEL[lvl]} (máximo)"
    else:  # travou (mesmo leve): volta um passo e fixa
        st["trava_em"] = lvl if st["trava_em"] is None else min(st["trava_em"], lvl)
        if lvl > 1:
            st["level"] = lvl - 1
        st["fase"] = "fixo"
        msg = f"travou em {quality.LABEL[lvl]}: fixado em {quality.LABEL[st['level']]}"
    data[game_id] = st
    _save(paths, data)
    quality.set_override(paths, game_id, console, quality.LABEL[st["level"]])
    return msg


def set_manual(paths: Paths, game_id: str, manual: bool, console: str = "") -> None:
    """Escolha manual no painel congela o automático; 'Automático' volta a calibrar de onde parou."""
    data = load(paths)
    st = data.get(game_id)
    if st is None and manual:
        st = {"level": None, "fase": "manual", "trava_em": None, "medidas": 0}
    elif st is not None:
        st["fase"] = "manual" if manual else ("fixo" if st.get("trava_em") else "subindo")
        if not manual and st.get("level"):
            quality.set_override(paths, game_id, console, quality.LABEL[st["level"]])
    if st is not None:
        data[game_id] = st
        _save(paths, data)


def needs_calibration(paths: Paths, game_id: str, console: str) -> bool:
    st = load(paths).get(game_id)
    return tuning.supported(console) and (st is None or st.get("fase") == "subindo")


def _calibration_failed(result) -> bool:
    if result is None or result is False:
        return True
    if isinstance(result, dict):
        if result.get("ok") is False or result.get("success") is False:
            return True
        status = result.get("status")
        if status is not None:
            s = str(status).lower()
            if any(k in s for k in ("erro", "error", "falh", "fail", "interromp", "cancel", "nao_calibr", "não_calibr")):
                return True
        return False
    if isinstance(result, str):
        s = result.lower()
        return not s.strip() or any(k in s for k in ("interrompida", "interrompido", "erro", "falha", "falhou"))
    return False


def _restore(paths: Paths, snapshot: dict, existed: bool) -> None:
    try:
        f = _file(paths)
        if existed:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1), "utf-8")
        else:
            try:
                f.unlink()
            except OSError:
                pass
    except Exception:
        pass


def calibrar_jogo(paths, game_id, console=None, *args, **kwargs):
    from . import bench

    if bench.launcher_pids():
        return None
    if bench.deck_ai_busy():
        return None
    try:
        snapshot = copy.deepcopy(load(paths))
        existed = _file(paths).exists()
    except Exception:
        snapshot, existed = {}, False
    result = bench.calibrate(paths, game_id, *args, **kwargs)
    if _calibration_failed(result):
        try:
            _restore(paths, snapshot, existed)
        except Exception:
            pass
    return result
