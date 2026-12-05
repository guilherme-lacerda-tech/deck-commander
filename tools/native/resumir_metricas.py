#!/usr/bin/env python3
"""Registra uma sessão MangoHud e resume CSV por quadro, sem dependências pip.

FPS médio = quadros / tempo; lows = inverso da média dos piores tempos
de quadro (ceil de 1%/0,1%); p99 usa nearest rank. Tempo abaixo de 50
é a soma dos frametimes > 20 ms. Não confunde FPS suavizado com quadros.
Formato de origem: https://github.com/flightlessmango/MangoHud/blob/master/src/logging.cpp
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import shutil
import signal
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def summarize(path: Path) -> dict:
    frames = []
    sensors: dict[str, list[float]] = {}
    rejected = 0
    header = None
    with path.open(encoding="utf-8-sig", errors="replace", newline="") as stream:
        for row in csv.reader(stream):
            names = [v.strip().lower() for v in row]
            if "frametime" in names and "fps" in names:
                header = names
                continue
            if header is None or not row:
                continue
            values = dict(zip(header, row))
            try:
                ft = float(values["frametime"])
                if not math.isfinite(ft) or ft <= 0:
                    raise ValueError("frametime inválido")
            except (KeyError, ValueError):
                rejected += 1
                continue
            frames.append(ft)
            for name in ("cpu_load", "gpu_load", "cpu_temp", "gpu_temp", "cpu_power", "gpu_power"):
                try:
                    value = float(values[name])
                    if math.isfinite(value):
                        weighted = sensors.setdefault(name, [0.0, 0.0])
                        weighted[0] += value * ft
                        weighted[1] += ft
                except (KeyError, ValueError):
                    pass
    if not frames:
        raise ValueError(f"CSV sem quadros válidos: {path}")
    frames.sort(reverse=True)
    total_ms = math.fsum(frames)

    def low(fraction):
        count = max(1, math.ceil(len(frames) * fraction))
        return 1000 * count / math.fsum(frames[:count])

    return {
        "csv": str(path), "frames": len(frames), "invalid_rows": rejected,
        "duration_seconds": total_ms / 1000,
        "fps_average": 1000 * len(frames) / total_ms,
        "fps_1_percent_low": low(0.01), "fps_0_1_percent_low": low(0.001),
        "frametime_p99_ms": frames[len(frames) - math.ceil(len(frames) * 0.99)],
        "seconds_below_50_fps": math.fsum(f for f in frames if f > 20) / 1000,
        "sensors_time_weighted_average": {k: v[0] / v[1] for k, v in sensors.items()},
        "method": "per-frame frametime in ms; lows use slowest ceil(N*fraction); p99 nearest rank",
    }


def run_session(game: str, command: list[str]) -> int:
    import fcntl

    folder = Path.home() / "native-logs" / game
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ".session.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError(f"Já existe sessão de {game} gravando métricas") from None
        stamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S-%f")
        before = set(folder.glob("*.csv"))
        env = os.environ.copy()
        env["MANGOHUD"] = "1"
        env["MANGOHUD_CONFIG"] = (
            f"output_folder={folder},autostart_log=1,log_duration=0,log_interval=0,"
            "fps,frametime,cpu_stats,gpu_stats,cpu_temp,gpu_temp,cpu_power,gpu_power,permit_upload=0"
        )
        # 05/12: jogo OpenGL (SoH) não carrega a camada Vulkan só com MANGOHUD=1; no Modo Jogo o gamescope ainda
        # aponta MANGOHUD_CONFIGFILE para o overlay dele. O wrapper `mangohud --dlsym` injeta o log também em GL.
        env.pop("MANGOHUD_CONFIGFILE", None)
        if shutil.which("mangohud") and command[:1] != ["mangohud"]:
            command = ["mangohud", "--dlsym", *command]
        result_wrapper = command[:2]
        if game == "gow":
            env["GOW_FPS"] = "1"
        log = folder / f"runner-{stamp}.log"
        result = {"game": game, "started": stamp, "runner_log": str(log),
                  "mangohud_config": env["MANGOHUD_CONFIG"], "wrapper": result_wrapper, "summaries": [], "errors": []}
        child = None
        previous = {}

        def forward(signum, _frame):
            if child is not None and child.poll() is None:
                os.killpg(child.pid, signum)

        try:
            for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
                previous[sig] = signal.signal(sig, forward)
            with log.open("x", encoding="utf-8") as stream:
                child = subprocess.Popen(command, env=env, stdout=stream,
                                         stderr=subprocess.STDOUT, start_new_session=True)
                result["exit_code"] = child.wait()
        except Exception as exc:
            result["exit_code"] = 1
            result["errors"].append(str(exc))
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
            for path in sorted(set(folder.glob("*.csv")) - before):
                if path.name.endswith("_summary.csv"):
                    continue
                try:
                    result["summaries"].append(summarize(path))
                except (OSError, ValueError) as exc:
                    result["errors"].append(str(exc))
            if not result["summaries"]:
                result["errors"].append("Nenhum CSV por quadro gerado; conferir runner log/MangoHud.")
            output = folder / f"resumo-{stamp}.json"
            output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"Resumo da sessão: {output}")
        return result["exit_code"] if result["exit_code"] >= 0 else 128 - result["exit_code"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", choices=("gow", "soh"))
    parser.add_argument("--csv", type=Path)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.csv:
        print(json.dumps(summarize(args.csv), ensure_ascii=False, indent=2))
        return 0
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not args.game or not command:
        parser.error("use --csv arquivo ou --game gow|soh -- comando")
    return run_session(args.game, command)


if __name__ == "__main__":
    sys.exit(main())
