"""Roda a cada 10 min (tarefa agendada). Quando o Deck aparece, envia o script e dispara a preparação do port PS4.

Não precisa de Claude. Idempotente: o próprio script do Deck pula etapas concluídas.
Estado: C:\\dev\\dc-consolida\\work\\retomada-local\\deck-preparacao.json
"""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

import os

# Endereço do Deck fica fora do repositório (público): variável DC_DECK_SSH ou ~/.config/deck-commander/deck_ssh.
_CFG = Path.home() / ".config" / "deck-commander" / "deck_ssh"
HOST = os.environ.get("DC_DECK_SSH") or (_CFG.read_text(encoding="utf-8").strip() if _CFG.is_file() else "deck@steamdeck")
CHAVE = str(Path.home() / ".ssh" / "deck_commander_ed25519")
REPO = Path(__file__).resolve().parents[2]
ESTADO = Path(r"C:\dev\dc-consolida\work\retomada-local\deck-preparacao.json")
REMOTO = "native/commander-exp"
SSH = ["ssh", "-i", CHAVE, "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "-o", "StrictHostKeyChecking=yes"]
ETAPAS = {"ps4_bb_fonte", "ps4_bb_build"}


def ssh(cmd: str, timeout=60) -> subprocess.CompletedProcess:
    return subprocess.run(SSH + [HOST, cmd], capture_output=True, text=True, timeout=timeout)


def scp(local: Path, remoto: str, timeout=1800) -> bool:
    r = subprocess.run(["scp", "-i", CHAVE, "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
                        str(local), f"{HOST}:{remoto}"], capture_output=True, timeout=timeout)
    return r.returncode == 0


def main() -> int:
    est = json.loads(ESTADO.read_text(encoding="utf-8")) if ESTADO.exists() else {}
    est["verificado_em"] = time.strftime("%Y-%m-%d %H:%M:%S")
    try:
        r = ssh(f"mkdir -p {REMOTO}/estado && ls {REMOTO}/estado; systemctl --user is-active commander-preparar")
    except subprocess.TimeoutExpired:
        r = None
    if r is None or r.returncode == 255:  # 255 = falha do ssh; outros códigos vêm do systemctl
        est["deck"] = "offline"
        ESTADO.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0
    linhas = r.stdout.split()
    concluidas = sorted(ETAPAS & set(linhas))
    rodando = "active" in linhas
    est.update(deck="online", concluidas=concluidas, rodando=rodando)
    est["rodar_port_enviado"] = scp(REPO / "tools" / "deck" / "rodar_port_ps4.sh", f"{REMOTO}/rodar_port_ps4.sh", timeout=60) \
        and ssh(f"sed -i 's/\\r$//' {REMOTO}/rodar_port_ps4.sh; chmod +x {REMOTO}/rodar_port_ps4.sh").returncode == 0
    if set(concluidas) != ETAPAS and not rodando:
        script = REPO / "tools" / "deck" / "preparar_port_ps4.sh"
        if scp(script, f"{REMOTO}/preparar_port_ps4.sh", timeout=120):
            p = ssh(f"sed -i 's/\\r$//' {REMOTO}/preparar_port_ps4.sh; systemctl --user reset-failed commander-preparar 2>/dev/null; "
                    f"systemd-run --user --unit=commander-preparar --setenv=DISPLAY=:0 bash $HOME/{REMOTO}/preparar_port_ps4.sh")
            est["disparado_em"] = time.strftime("%Y-%m-%d %H:%M:%S") if p.returncode == 0 else f"falha: {p.stderr[-300:]}"
    try:
        est["log_cauda"] = ssh(f"tail -15 {REMOTO}/preparar.log 2>/dev/null").stdout[-2000:]
    except subprocess.TimeoutExpired:
        pass
    ESTADO.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
