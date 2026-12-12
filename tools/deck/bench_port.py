#!/usr/bin/env python3
"""Benchmark de um port no Steam Deck (roda NO Deck, chamado por dc.native.remaster_fabrica).

Uso: python3 bench_port.py <json>   com {"comando": [...], "cwd": "...", "segundos": 120, "env": {...}, "rotulo": "..."}
Mede com MangoHud (FPS, 1% low, frametime p99 via dc.medicao.mangohud_csv) e amostra /proc e /sys a cada 1 s:
CPU total e núcleo mais ocupado, GPU ocupada, RAM usada, temperaturas, watts do APU, xruns de áudio (início/fim).
Termina o grupo de processos ao fim da janela; "travou" = saiu sozinho antes do fim. Saída: uma linha JSON.
Não altera saves nem a instalação: o comando é o do build entregue, com o ambiente pedido.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path.home() / "deck-commander"))


def _cpu():
    linhas = Path("/proc/stat").read_text().splitlines()
    out = {}
    for l in linhas:
        if l.startswith("cpu"):
            p = l.split()
            v = list(map(int, p[1:8]))
            out[p[0]] = (sum(v), v[3] + v[4])
    return out


def _uso(a, b):
    res = {}
    for k in b:
        tot, ocio = b[k][0] - a[k][0], b[k][1] - a[k][1]
        res[k] = 100.0 * (tot - ocio) / tot if tot else 0.0
    return res


def _gpu():
    for p in Path("/sys/class/drm").glob("card*/device/gpu_busy_percent"):
        try:
            return float(p.read_text())
        except (OSError, ValueError):
            pass
    return None


def _ram_mb():
    m = {l.split(":")[0]: int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines()}
    return (m["MemTotal"] - m["MemAvailable"]) / 1024


def _temps():
    t = {}
    for d in Path("/sys/class/hwmon").glob("hwmon*"):
        try:
            nome = (d / "name").read_text().strip()
            t[nome] = max(int(x.read_text()) / 1000 for x in d.glob("temp*_input"))
        except (OSError, ValueError):
            pass
    return t


def _pids_do_grupo(pgid: int) -> set[int]:
    out = set()
    for d in Path("/proc").iterdir():
        if d.name.isdigit():
            try:
                if os.getpgid(int(d.name)) == pgid:
                    out.add(int(d.name))
            except OSError:
                pass
    return out


def _audio_ativo(pids: set[int]) -> bool | None:
    """O jogo tem stream de saída de áudio no PipeWire (validação de áudio: o som chegou ao mixer)."""
    try:
        r = subprocess.run(["pactl", "-f", "json", "list", "sink-inputs"], capture_output=True, timeout=10)
        d = json.loads(r.stdout or b"[]")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    return any(str(x.get("properties", {}).get("application.process.id")) in {str(p) for p in pids} for x in d)


def _controle_aberto(pids: set[int]) -> bool:
    """Algum processo do jogo abriu um dispositivo de controle (/dev/input/event*, hidraw, uinput)."""
    for p in pids:
        try:
            for fd in Path(f"/proc/{p}/fd").iterdir():
                alvo = os.readlink(fd)
                if alvo.startswith(("/dev/input/event", "/dev/input/js", "/dev/hidraw", "/dev/uinput")):
                    return True
        except OSError:
            continue
    return False


def _captura(destino: Path) -> dict:
    """Tela pelo gamescope (Gaming Mode). PNG quase todo de uma cor só comprime para poucos KB: tela preta/travada."""
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["gamescopectl", "screenshot", str(destino)], capture_output=True, timeout=15)
        time.sleep(1.5)
        if destino.is_file():
            n = destino.stat().st_size
            return {"arquivo": str(destino), "bytes": n, "tela_preta_provavel": n < 30_000}
    except (OSError, subprocess.TimeoutExpired):
        pass
    return {"arquivo": None, "motivo": "sem gamescope (fora do Gaming Mode) — validação visual fica para revisão"}


def medir(cfg: dict) -> dict:
    from dc import perf
    from dc.medicao import mangohud_csv
    seg = int(cfg.get("segundos", 120))
    pedido = {k: str(v) for k, v in (cfg.get("env") or {}).items()}
    extra = pedido.pop("MANGOHUD_CONFIG_EXTRA", None)  # ex.: fps_limit=60 (vai dentro da config do MangoHud)
    cmd, log_dir = perf.wrap_command(list(cfg["comando"]), seconds=seg + 5)
    if extra:
        cmd = [c + "," + extra if c.startswith(("MANGOHUD_CONFIG=", "--env=MANGOHUD_CONFIG=")) else c for c in cmd]
    env = dict(os.environ, **pedido)
    xr0 = perf.audio_xruns()
    inicio = time.time()
    proc = subprocess.Popen(cmd, cwd=cfg.get("cwd") or None, env=env, start_new_session=True,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    amostras, travou = [], None
    ant = _cpu()
    validacao = {"audio_ativo": None, "controle_aberto": None, "capturas": []}
    pastas_cap = Path.home() / ".local/share/deck-commander/remaster/capturas" / str(cfg.get("rotulo", "x")).replace(":", "_").replace("/", "_")
    while time.time() - inicio < seg:
        time.sleep(1)
        if proc.poll() is not None:
            travou = {"rc": proc.returncode, "aos_s": round(time.time() - inicio, 1)}
            break
        cur = _cpu()
        u = _uso(ant, cur)
        ant = cur
        decorrido = time.time() - inicio
        n_cap = len(validacao["capturas"])
        if (n_cap == 0 and decorrido >= seg * 0.4) or (n_cap == 1 and decorrido >= seg * 0.8):
            pids = _pids_do_grupo(proc.pid)
            a = _audio_ativo(pids)
            validacao["audio_ativo"] = bool(validacao["audio_ativo"]) or a if a is not None else validacao["audio_ativo"]
            validacao["controle_aberto"] = bool(validacao["controle_aberto"]) or _controle_aberto(pids)
            validacao["capturas"].append(_captura(pastas_cap / f"{int(time.time())}.png"))
        nucleos = [v for k, v in u.items() if k != "cpu"]
        amostras.append({"cpu": u.get("cpu"), "nucleo_max": max(nucleos) if nucleos else None, "gpu": _gpu(),
                         "ram_mb": _ram_mb(), "temps": _temps(), "watts": perf.apu_watts()})
    if proc.poll() is None:
        os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
    erro = (proc.stderr.read() or b"")[-4000:].decode("utf-8", "replace") if proc.stderr else ""
    log = perf.newest_log(log_dir, inicio)
    mh = mangohud_csv.resumir(log.read_text("utf-8", "replace"), minimo_s=min(60.0, seg * 0.5)) if log else \
        {"valido": False, "motivo": "MangoHud não gravou log (o build usa Vulkan/OpenGL com a camada?)"}
    xr1 = perf.audio_xruns()

    def media(k):
        v = [a[k] for a in amostras if a.get(k) is not None]
        return round(sum(v) / len(v), 1) if v else None

    def maximo(k):
        v = [a[k] for a in amostras if a.get(k) is not None]
        return round(max(v), 1) if v else None
    temps = {}
    for a in amostras:
        for n, v in a["temps"].items():
            temps[n] = max(temps.get(n, 0), v)
    xr = None
    if xr0 is not None and xr1 is not None:
        xr = sum(max(0, xr1.get(k, 0) - xr0.get(k, 0)) for k in xr1)
    return {"rotulo": cfg.get("rotulo"), "segundos": seg, "env": cfg.get("env") or {}, "mangohud": mh,
            "cpu_medio": media("cpu"), "nucleo_max_medio": media("nucleo_max"), "gpu_medio": media("gpu"),
            "ram_mb_max": maximo("ram_mb"), "watts_medio": media("watts"), "temps_max": temps,
            "xruns_audio": xr, "travou": travou, "validacao": validacao, "stderr_fim": erro[-1500:], "amostras_sistema": len(amostras)}


if __name__ == "__main__":
    print(json.dumps(medir(json.loads(sys.argv[1])), ensure_ascii=False))
