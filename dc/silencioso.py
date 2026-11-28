"""Modo silencioso / proteção do jogo (2.0 §22).

Com jogo aberto no Deck:
- downloads ficam limitados (padrão 3 MB/s) — continuam, mas não disputam disco e rede com o jogo;
- os serviços pesados do Deck Commander (IA de tradução, tradução, qBittorrent, atualização de ports) passam a ter
  prioridade baixa de CPU e disco (CPUWeight/IOWeight do systemd, só enquanto o jogo roda): continuam trabalhando
  quando sobra, nunca roubam do jogo. Nenhum processo é encerrado.
Ao fechar o jogo, tudo volta como estava (o limite anterior do qBittorrent é guardado e restaurado).
Configuração: config/silencioso.json {"ligado": true, "limite_kib": 3072}. Por /silencioso no bot.
"""
from __future__ import annotations

import fnmatch
import subprocess
import time

from .arquivo_json import gravar, ler

PADRAO = {"ligado": True, "limite_kib": 3072}
PESADOS = ("deck-commander-ollama.service", "deck-commander-qbittorrent.service", "deck-commander-traducao-*",
           "dc-port-*", "dc-capas-*")
PESO_BAIXO, PESO_NORMAL = 10, 100


def config(paths) -> dict:
    return {**PADRAO, **ler(paths.config / "silencioso.json", {})}


def definir(paths, **kw) -> dict:
    c = {**config(paths), **kw}
    gravar(paths.config / "silencioso.json", c)
    return c


def _estado_path(paths):
    return paths.state / "silencioso.json"


def ativo(paths) -> bool:
    return bool(ler(_estado_path(paths), {}).get("ativo"))


def _unidades(run=subprocess.run) -> list[str]:
    r = run(["systemctl", "--user", "list-units", "--plain", "--no-legend", "--state=active", "--type=service"],
            capture_output=True, text=True, timeout=15)
    nomes = [ln.split()[0] for ln in (r.stdout or "").splitlines() if ln.strip()]
    return [n for n in nomes if any(fnmatch.fnmatch(n, p) for p in PESADOS)]


def _peso(unidades: list[str], peso: int, run=subprocess.run) -> None:
    for u in unidades:
        run(["systemctl", "--user", "set-property", "--runtime", u, f"CPUWeight={peso}", f"IOWeight={peso}"],
            capture_output=True, timeout=15)


def aplicar(paths, qbt, jogando: bool, run=subprocess.run, agora: float | None = None) -> str | None:
    """Chamado a cada ciclo do serviço de energia. Devolve uma frase para o log quando muda algo."""
    cfg = config(paths)
    est = ler(_estado_path(paths), {})
    if jogando and cfg["ligado"]:
        # unidades novas (tradução que começou no meio do jogo) também entram na prioridade baixa
        unidades = _unidades(run)
        novas = [u for u in unidades if u not in est.get("unidades", [])]
        if est.get("ativo"):
            if novas:
                _peso(novas, PESO_BAIXO, run)
                gravar(_estado_path(paths), {**est, "unidades": sorted(set(est["unidades"]) | set(novas))})
            return None
        anterior = None
        try:
            anterior = qbt.limite_download()
            qbt.definir_limite_download(cfg["limite_kib"] * 1024)
        except Exception:  # noqa: BLE001 - qBittorrent fora do ar: protege o resto mesmo assim
            pass
        _peso(unidades, PESO_BAIXO, run)
        gravar(_estado_path(paths), {"ativo": True, "desde": agora or time.time(), "limite_anterior": anterior,
                                     "unidades": unidades})
        return f"jogo aberto: downloads limitados a {cfg['limite_kib'] // 1024} MB/s e {len(unidades)} serviço(s) em prioridade baixa"
    if est.get("ativo"):
        try:
            qbt.definir_limite_download(int(est.get("limite_anterior") or 0))
        except Exception:  # noqa: BLE001
            pass
        _peso([u for u in est.get("unidades", [])], PESO_NORMAL, run)
        gravar(_estado_path(paths), {"ativo": False})
        return "jogo fechado: downloads e serviços de volta ao normal"
    return None


def texto(paths) -> str:
    cfg, est = config(paths), ler(_estado_path(paths), {})
    if not cfg["ligado"]:
        return "Modo silencioso desligado: nada muda quando você joga. /silencioso sim liga."
    agora = "ATIVO agora (jogo aberto)" if est.get("ativo") else "esperando (nenhum jogo aberto)"
    return (f"Modo silencioso: {agora}.\nCom jogo aberto: downloads até {cfg['limite_kib'] // 1024} MB/s e tradução/IA/"
            "atualizações em prioridade baixa (continuam, sem atrapalhar o jogo). Nada é fechado.\n"
            "/silencioso nao desliga · /silencioso limite <MB/s>")
