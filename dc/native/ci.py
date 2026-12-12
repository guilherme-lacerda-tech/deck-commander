"""Integração contínua: a suíte inteira do branch das IAs roda no isolamento (bubblewrap) do Steam Deck.

- Só quando o código mudou desde a última rodada e passou INTERVALO_S; nunca com jogo aberto no Deck
  (não atrapalha quem está jogando) e nunca se o Codex reservou o recurso "deck".
- Resultado em <base>/ci/ultima_suite.json {"commit", "ts", "rc", "resumo", "falhas": ["tests/x.py::test_y"]}
  e histórico em <base>/ci/historico.jsonl. dc.native.necessidades transforma falhas em objetivos de reparo.
- Nenhum código das IAs roda no Windows: o Deck recebe um `git archive` e testa em /tmp com dc.test_runner.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
INTERVALO_S = 3 * 3600
CHAVE = Path.home() / ".ssh" / "deck_commander_ed25519"
_thread: threading.Thread | None = None


def host() -> str | None:
    h = os.environ.get("DC_DECK_SSH")
    if h:
        return h
    try:
        return (Path.home() / ".config" / "deck-commander" / "deck_ssh").read_text("utf-8").strip() or None
    except OSError:
        return None


def _ssh(h: str, cmd: str, entrada: bytes | None = None, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(["ssh", "-i", str(CHAVE), "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", h, cmd],
                          input=entrada, capture_output=True, timeout=timeout)


def falhas(saida: str) -> list[str]:
    return sorted(set(re.findall(r"^(?:FAILED|ERROR) (tests/\S+?)(?: - |$)", saida, re.M)))


def precisa(base: Path, commit: str, agora: float) -> bool:
    try:
        u = json.loads((base / "ci" / "ultima_suite.json").read_text("utf-8"))
    except (OSError, ValueError):
        return True
    return u.get("commit") != commit and agora - u.get("ts", 0) >= INTERVALO_S


def rodar(base: Path, *, agora: float | None = None, ssh=_ssh) -> dict | None:
    agora = agora or time.time()
    h = host()
    if not h or not CHAVE.is_file():
        return None
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    if not commit or not precisa(base, commit, agora):
        return None
    from dc.native import coordenacao
    if coordenacao.reservar(base, "claude-ci", "deck", 30, "suíte completa no isolamento do Deck") is not None:
        return None
    try:
        jogo = ssh(h, "pgrep -f '[S]teamLaunch AppId=' >/dev/null && echo JOGO || echo LIVRE", timeout=30)
        if b"LIVRE" not in jogo.stdout:
            return None
        tar = subprocess.run(["git", "archive", "--format=tar", commit], cwd=REPO, capture_output=True, timeout=120).stdout
        script = ("rm -rf /tmp/dc-ci && mkdir -p /tmp/dc-ci && tar -x -C /tmp/dc-ci && cd ~/deck-commander && python3 - <<'EOF'\n"
                  "from pathlib import Path\nfrom dc import test_runner\n"
                  "r=test_runner.run(Path('/tmp/dc-ci'), Path.home()/'.local/share/deck-commander/venv/bin/python')\n"
                  "print('@@RC', r.returncode); print((r.stdout or '') + (r.stderr or ''))\nEOF")
        r = ssh(h, script, entrada=tar, timeout=2400)
        saida = r.stdout.decode("utf-8", "replace")
        m = re.search(r"@@RC (-?\d+)", saida)
        if not m:
            return None  # conexão caiu: não registra resultado falso
        res = {"commit": commit, "ts": agora, "rc": int(m.group(1)), "falhas": falhas(saida),
               "resumo": (saida.strip().splitlines() or [""])[-1][:300]}
    finally:
        coordenacao.devolver(base, "claude-ci", "deck")
    d = base / "ci"
    d.mkdir(parents=True, exist_ok=True)
    (d / "ultima_suite.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf-8")
    with (d / "historico.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(res, ensure_ascii=False) + "\n")
    return res


def ciclo(base: Path) -> None:
    """Dispara em segundo plano (o worker não espera a suíte)."""
    global _thread
    if _thread is not None and _thread.is_alive():
        return
    _thread = threading.Thread(target=lambda: _seguro(base), daemon=True, name="ci-deck")
    _thread.start()


def _seguro(base: Path) -> None:
    try:
        rodar(base)
    except Exception as e:  # noqa: BLE001
        d = base / "ci"
        d.mkdir(parents=True, exist_ok=True)
        with (d / "erros.log").open("a", encoding="utf-8") as f:
            f.write(f"{time.ctime()} {type(e).__name__}: {e}\n")
