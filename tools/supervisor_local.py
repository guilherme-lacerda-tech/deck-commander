"""Supervisor da execução local: garante gateway PS4/Ollama (8091) e o worker de IA vivos, sem duplicar.

Roda rápido e sai (tarefa agendada a cada 5 min chama de novo):
    pythonw tools/supervisor_local.py
Não reinicia nada que esteja saudável. Log: work/retomada-local/supervisor.log.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

# DC_SUPERVISOR_SILENCIOSO_V1
if os.name == "nt":
    import inspect
    import copy

    _OriginalPopen = subprocess.Popen
    _PopenSignature = inspect.signature(_OriginalPopen)

    class _SilentPopen(_OriginalPopen):
        def __init__(self, *args, **kwargs):
            bound = _PopenSignature.bind(*args, **kwargs)
            flags = bound.arguments.get("creationflags", 0)

            if not flags & (0x00000008 | 0x00000010):
                flags |= subprocess.CREATE_NO_WINDOW

            bound.arguments["creationflags"] = flags

            info = bound.arguments.get("startupinfo")
            info = copy.copy(info) if info else subprocess.STARTUPINFO()
            info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            info.wShowWindow = subprocess.SW_HIDE
            bound.arguments["startupinfo"] = info

            super().__init__(*bound.args, **bound.kwargs)

    subprocess.Popen = _SilentPopen


REPO = Path(__file__).resolve().parents[1]
BASE = Path(os.environ.get("DC_RETOMADA_DIR", r"C:\dev\dc-consolida\work\retomada-local"))
LOG = BASE / "supervisor.log"
PYW = Path(sys.executable).with_name("pythonw.exe") if os.name == "nt" else Path(sys.executable)
FLAGS = 0x00000008 | 0x00000200 if os.name == "nt" else 0  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP


def log(msg: str) -> None:
    BASE.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")


def gateway_vivo() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8091/health", timeout=3) as r:
            return json.load(r).get("status") == "ok"
    except Exception:
        return False


def lancar(args: list[str], nome: str) -> None:
    saida = (BASE / f"{nome}.out.log").open("a", encoding="utf-8")
    exe = str(PYW if PYW.exists() else sys.executable)
    subprocess.Popen([exe, *args], cwd=REPO, stdout=saida, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                     creationflags=FLAGS, close_fds=True)
    log(f"iniciado {nome}: {' '.join(args)}")


def worker_vivo() -> bool:
    trava = BASE / "worker_ia.lock"
    if not trava.exists():
        return False
    try:
        from dc.native.trava_unica import processo_vivo
        return processo_vivo(int(json.loads(trava.read_text())["pid"]))
    except Exception:
        return False


def garantir_varredura_acervo() -> None:
    """Uma varredura do acervo por hora (detecta jogos que terminaram de transferir). Sem duplicar."""
    cfg = BASE / "acervo_caminhos.json"
    if not cfg.exists():
        return
    try:
        from types import SimpleNamespace
        from dc.native import fila
        paths = SimpleNamespace(state=BASE / "estado")
        etapa = "varredura-" + time.strftime("%Y%m%d%H")
        # O agendador do Windows deve ignorar instâncias sobrepostas.
        # A deduplicação da fila não cobre as tarefas concluídas.
        if any(t.get("projeto") == "dc" and t.get("edicao") == "acervo"
               and t.get("etapa") == etapa for t in fila.listar(paths)):
            return
        fila.pedir(paths, "dc", "acervo", etapa, prioridade=3, max_tentativas=2, recurso_preferido="cpu",
                   orcamento={"tipo": "deterministico", "timeout_s": 900,
                              "argv": ["python", "-m", "dc.acervo", "--estado", str(BASE / "acervo_estado.json"),
                                       "--estavel-s", "600", *json.loads(cfg.read_text(encoding="utf-8"))]})
    except Exception as e:  # o supervisor nunca cai por isso
        log(f"varredura do acervo não enfileirada: {e}")


def main() -> int:
    sys.path.insert(0, str(REPO))
    if not gateway_vivo():
        lancar(["-m", "dc.no_ps4", "servir"], "gateway")
        for _ in range(20):
            time.sleep(0.5)
            if gateway_vivo():
                break
        log(f"gateway {'ok' if gateway_vivo() else 'NAO respondeu'}")
    garantir_varredura_acervo()
    try:  # publica saídas aprovadas e libera dependentes (idempotente)
        from tools import publicar_aprovados
        rel = publicar_aprovados.main_silencioso()
        if any(rel.get(k) for k in ("publicadas", "recusadas", "retomadas")):
            log(f"publicacao {rel}")
    except Exception as e:  # nunca derruba o supervisor
        log(f"publicacao ERRO {e!r}")
    # o worker só sobe depois de aprovado pelo oráculo (o coordenador cria o marcador)
    if (BASE / "worker_ia.habilitado").exists() and not worker_vivo():
        lancar(["-m", "dc.native.worker_ia", "--loop"], "worker_ia")
    try:  # drenagem abandonada (sessão caiu no meio): devolve as tarefas pausadas à fila
        dren = BASE / "drenagem.json"
        if dren.exists() and time.time() - dren.stat().st_mtime > 7200:
            from types import SimpleNamespace
            from dc.native import fila as _fila
            for tid in json.loads(dren.read_text(encoding="utf-8")):
                try:
                    _fila.retomar(SimpleNamespace(state=BASE / "estado"), tid)
                except ValueError:
                    pass
            dren.unlink()
            log("drenagem abandonada desfeita")
    except Exception as e:
        log(f"drenagem ERRO {e!r}")
    try:  # refações automáticas das falhas (troca de modelo, herda erro e código)
        from tools import recuperar_falhas
        rel = recuperar_falhas.main_silencioso()
        if rel["criadas"] or rel["revisao"] or rel.get("paradas"):
            log(f"recuperacao {rel}")
    except Exception as e:
        log(f"recuperacao ERRO {e!r}")
    try:  # último degrau: critério bloqueado -> Codex, só com crédito oficial disponível (destacado, não espera)
        from tools import escalar_pago
        rel_pago = escalar_pago.ciclo()
        if rel_pago.get("estado") in ("lancado", "sem_credito"):
            log(f"escalonamento pago {rel_pago}")
    except Exception as e:
        log(f"escalonamento pago ERRO {e!r}")
    try:  # implementações completas que aguardavam dependência (validadas no oráculo original)
        from tools import integrar_implementacoes
        rel_impl = integrar_implementacoes.tentar_pendentes()
        if rel_impl:
            log(f"implementacoes pendentes {rel_impl}")
    except Exception as e:
        log(f"implementacoes ERRO {e!r}")
    try:  # specs revisadas adiadas (aplica só com a etapa ociosa)
        from tools import specs_pendentes
        feitos = specs_pendentes.main_silencioso()
        if feitos:
            log(f"specs revisadas aplicadas {feitos}")
    except Exception as e:
        log(f"specs ERRO {e!r}")
    try:  # caixa OneDrive: respostas do ChatGPT + DECK_COMMANDER_STATUS.md (nunca derruba o supervisor)
        from tools import caixa_onedrive
        for ev in caixa_onedrive.ciclo(gateway_vivo(), worker_vivo()):
            log(f"caixa {ev}")
    except Exception as e:
        log(f"caixa ERRO {e!r}")
    try:  # governança global das IAs pagas (fora do repo): monitor determinístico, sem rede externa nem tokens
        gov = Path(os.environ.get("IA_GOVERNANCA_DIR", r"C:\dev\IA-GOVERNANCA")) / "ciclo.py"
        if gov.is_file():
            r = subprocess.run([sys.executable, "-I", str(gov)], cwd=str(gov.parent), timeout=120,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if r.returncode:
                log(f"governanca rc={r.returncode}")
    except Exception as e:  # nunca derruba o supervisor
        log(f"governanca ERRO {e!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
