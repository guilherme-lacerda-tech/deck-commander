"""Publica saídas aprovadas pelo worker no repositório e libera tarefas dependentes.

Fluxo (idempotente, chamado pelo supervisor a cada ciclo):
1. Para cada tarefa ia_codigo CONCLUIDA com arquivo em <base>/aprovados/<id>/<saida>
   que ainda não está igual no repositório: copia, roda o oráculo no repositório e,
   se passar, faz commit. Falha no repositório não é publicada (fica registrada).
2. Após publicar, move os worktrees dos slots para o novo commit com
   `git checkout --detach` (preserva arquivos não rastreados de tarefas em curso).
3. Retoma tarefas PAUSADAS cujo orcamento["depende"] (etapas) estão todas
   CONCLUIDAS e com a saída presente no HEAD do repositório.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

BASE = Path(os.environ.get("DC_RETOMADA_DIR", r"C:\dev\dc-consolida\work\retomada-local"))
REPO = Path(__file__).resolve().parents[1]


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=check)


def _no_head(repo: Path, rel: str) -> bytes | None:
    r = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=repo, capture_output=True)
    return r.stdout if r.returncode == 0 else None


def _lf(b: bytes) -> bytes:
    return b.replace(b"\r\n", b"\n")


def _tarefas(fila, paths) -> list[dict]:
    return list(fila.listar(paths))


def _dep_publicada(etapa: str, concluidas: dict, repo: Path, consumidor: Path | None = None) -> bool:
    """Etapa (ou refação "<etapa>-rN") concluída e com a saída presente no HEAD."""
    for nome, t in concluidas.items():
        if nome == etapa or (nome.startswith(etapa + "-r") and nome[len(etapa) + 2:].isdigit()):
            saida = (t.get("orcamento") or {}).get("saida", "")
            if _no_head(repo, saida) is not None and (consumidor is None or _no_head(consumidor, saida) is not None):
                return True
    return False


def publicar(base: Path, repo: Path, slots: dict[str, Path], fila, rodar_oraculo=None) -> dict:
    paths = SimpleNamespace(state=base / "estado")
    rodar_oraculo = rodar_oraculo or (lambda rp, oraculo: subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", oraculo],
        cwd=rp, capture_output=True, text=True, timeout=900).returncode == 0)
    rel = {"publicadas": [], "publicadas_saidas": [], "recusadas": [], "retomadas": [], "slots": {}}
    tarefas = _tarefas(fila, paths)
    for t in tarefas:
        orc = t.get("orcamento") or {}
        if t.get("estado") != "CONCLUIDA" or orc.get("tipo") != "ia_codigo":
            continue
        aprovado = base / "aprovados" / t["id"] / orc["saida"]
        if not aprovado.is_file():
            continue
        conteudo = aprovado.read_bytes()
        no_head = _no_head(repo, orc["saida"])
        if no_head is not None and _lf(no_head) == _lf(conteudo):
            continue
        destino = repo / orc["saida"]
        anterior = destino.read_bytes() if destino.exists() else None
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
        if rodar_oraculo(repo, orc["oraculo"]):
            _git(repo, "add", orc["saida"])
            if _git(repo, "diff", "--cached", "--quiet", check=False).returncode == 0:
                continue  # conteúdo já publicado (diferença só de fim de linha)
            _git(repo, "commit", "-q", "-m",
                 f"Publica {t['etapa']} (IA local {orc.get('modelo')}, oráculo {orc['oraculo']})")
            rel["publicadas"].append(t["etapa"])
            rel["publicadas_saidas"].append(orc["saida"])
        else:
            if anterior is None:
                destino.unlink()
            else:
                destino.write_bytes(anterior)
            rel["recusadas"].append(t["etapa"])
    if rel["publicadas"]:
        head = _git(repo, "rev-parse", "HEAD").stdout.strip()
        for nome, caminho in slots.items():
            caminho = Path(caminho)
            if caminho.resolve() == repo.resolve():
                continue
            for etapa_saida in rel["publicadas_saidas"]:
                # a cópia não rastreada deixada pelo worker no slot bloquearia o checkout;
                # só é removida se idêntica à publicada
                f = caminho / etapa_saida
                if f.is_file() and _git(caminho, "ls-files", "--error-unmatch", etapa_saida, check=False).returncode != 0                         and _lf(f.read_bytes()) == _lf((repo / etapa_saida).read_bytes()):
                    f.unlink()
            r = _git(caminho, "checkout", "-q", "--detach", head, check=False)
            rel["slots"][nome] = "ok" if r.returncode == 0 else r.stderr.strip()[:200]
    concluidas = {t["etapa"]: t for t in tarefas if t.get("estado") == "CONCLUIDA"}
    for t in _tarefas(fila, paths):
        dep = (t.get("orcamento") or {}).get("depende") or []
        if t.get("estado") != "PAUSADA" or not dep:
            continue
        consumidor = slots.get(t.get("recurso_preferido") or "")
        prontas = all(_dep_publicada(e, concluidas, repo, Path(consumidor) if consumidor else None) for e in dep)
        if prontas:
            fila.retomar(paths, t["id"])
            rel["retomadas"].append(t["etapa"])
    return rel


def main_silencioso() -> dict:
    sys.path.insert(0, str(REPO))
    from dc.native import fila
    slots = json.loads((BASE / "slots.json").read_text(encoding="utf-8"))
    return publicar(BASE, REPO, {k: Path(v) for k, v in slots.items()}, fila)


def main(argv=None) -> int:
    print(json.dumps(main_silencioso(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
