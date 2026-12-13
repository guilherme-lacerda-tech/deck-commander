"""Escalonamento automático para IA paga (Codex) de critérios que as IAs locais/gratuitas não resolveram.

Último degrau da escada (pedido do dono 13/12): refações por modelo -> mesma falha repetida encerra a
abordagem -> replanejamento -> AQUI. Só roda com evidência de crédito oficial disponível:
- cota do Codex lida pela governança (C:/dev/IA-GOVERNANCA/estado/snapshot.json, rate_limits oficiais),
  coletada há pouco, sem limite oficial em vigor, sessão < LIMITE_SESSAO e semana < LIMITE_SEMANA;
- no máximo 1 execução por vez e 1 a cada INTERVALO_S; até MAX_TAREFAS critérios por execução.
Sem crédito confirmado: nada é gasto e o critério espera (aviso no relatório), as IAs locais seguem.

O Codex trabalha num worktree isolado e só escreve a saída de cada tarefa. A entrega NUNCA é aceita
pela palavra dele: tools/integrar_implementacoes.py roda o oráculo original congelado e a checagem
estática (só achados novos), e o portão (tools/publicar_aprovados.py) roda a suíte completa antes do
commit, que registra "implementação Codex" + trailer Implementado-por.

Uso: chamado pelo supervisor a cada ciclo (`ciclo()`); `--executar <worktree>` é o processo destacado.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

BASE = Path(os.environ.get("DC_RETOMADA_DIR", r"C:\dev\dc-consolida\work\retomada-local"))
REPO = Path(__file__).resolve().parents[1]
GOV = Path(os.environ.get("IA_GOVERNANCA_DIR", r"C:\dev\IA-GOVERNANCA"))
ESTADO = "escalonamento_pago.json"
INTERVALO_S = 3 * 3600
MAX_TAREFAS = 4
LIMITE_SESSAO = 75.0
LIMITE_SEMANA = 90.0
COTA_MAX_IDADE_S = 2 * 3600
TIMEOUT_CODEX_S = 90 * 60
CODEX_CONHECIDO = r"C:\Program Files\WindowsApps\OpenAI.Codex_26.1201.5006.0_x64__2p2nqsd0c76g0\app\resources\codex.exe"


def _ler(p: Path, padrao):
    try:
        return json.loads(p.read_text("utf-8"))
    except (OSError, ValueError):
        return padrao


def _iso(s: str | None) -> float | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def credito_codex(gov: Path = GOV, agora: float | None = None) -> tuple[bool, str]:
    """(pode gastar, motivo). Só dado oficial e recente; desconhecido = não gasta (o trabalho segue local)."""
    agora = time.time() if agora is None else agora
    q = (_ler(gov / "estado" / "snapshot.json", {}).get("quotas") or {}).get("codex") or {}
    lim = _iso(q.get("limite_oficial_ate"))
    if lim and lim > agora:
        return False, f"limite oficial do Codex até {q['limite_oficial_ate']}"
    col = _iso(q.get("coletado_em"))
    if q.get("desatualizado") or col is None or agora - col > COTA_MAX_IDADE_S:
        return False, "cota oficial do Codex desconhecida ou desatualizada"
    s, w = q.get("session_percent"), q.get("weekly_percent")
    if s is None or w is None:
        return False, "cota oficial do Codex incompleta"
    if s >= LIMITE_SESSAO or w >= LIMITE_SEMANA:
        return False, f"cota do Codex alta (sessão {s}%, semana {w}%): preserva para o dono"
    return True, f"sessão {s}%, semana {w}% (oficial, coletado {q.get('coletado_em')})"


def candidatos(base: Path, repo: Path, rows: list[dict], estado: dict, agora: float) -> list[dict]:
    """Critérios bloqueados cuja versão mais recente tem tarefa, spec e oráculo no repositório."""
    sys.path.insert(0, str(repo))
    from dc.native import planejador_aberto as pa
    sit = pa.situacao(base, rows)
    out = []
    for et, s in sit.items():
        if s["estado"] != "bloqueado":
            continue
        ant = (estado.get("itens") or {}).get(et) or {}
        if ant.get("tentativas", 0) >= 2 or agora - ant.get("ts", 0) < 24 * 3600:
            continue  # já foi ao Codex 2 vezes, ou há menos de 24 h
        ts = [t for t in rows if t.get("etapa", "").startswith(et + "-v") and (t.get("orcamento") or {}).get("oraculo")]
        if not ts:
            continue
        u = max(ts, key=lambda t: t.get("atualizado_em") or 0)
        orc = u["orcamento"]
        etapa = u["etapa"].rsplit("-r", 1)[0] if u["etapa"].rsplit("-r", 1)[-1].isdigit() else u["etapa"]
        if not (repo / orc["oraculo"]).is_file() or not orc.get("saida"):
            continue
        out.append({"criterio": et, "etapa": etapa, "saida": orc["saida"], "oraculo": orc["oraculo"],
                    "spec": orc.get("spec"), "contexto": orc.get("contexto") or [],
                    "erro": (u.get("erro") or "")[-600:]})
    return out[:MAX_TAREFAS]


def _brief(itens: list[dict]) -> str:
    linhas = ["# Escalonamento automático (Empresa Virtual) — IA paga como último recurso", "",
              "Worktree ISOLADO. Não faça commit, push nem mude de branch. As IAs locais falharam nestas tarefas.",
              "", "## Regras (o portão confere tudo de novo, sua palavra não basta)",
              "- NUNCA altere arquivos em `tests/` (oráculos congelados) nem as specs.",
              "- Altere SOMENTE o arquivo de saída de cada tarefa; não remova nem renomeie nada que já existe.",
              "- Não acrescente rede, subprocess, exec/eval, ctypes, shutil, importlib, remoção de arquivos.",
              "- Leia spec e oráculo; implemente; se conseguir, rode o oráculo com pytest (pode falhar no sandbox: tudo bem).",
              "- Copie a saída final para `implementacoes/<ETAPA>/<saida>` (mesmo caminho relativo).",
              "- Se não conseguir, registre em `implementacoes/NAO_RESOLVIDAS.md` e siga.",
              "- No fim, `implementacoes/RELATORIO.md`: por tarefa, o que fez e se testou.", "", "## Tarefas"]
    for i, it in enumerate(itens, 1):
        linhas.append(f"{i}. {it['etapa']} | saída {it['saida']} | oráculo {it['oraculo']} | spec {it['spec']} | "
                      f"contexto {', '.join(it['contexto']) or '-'} | último erro: {it['erro'][-200:].strip()}")
    return "\n".join(linhas) + "\n"


def _codex_exe() -> str | None:
    for c in [os.environ.get("DC_CODEX_EXE"), *sorted(glob.glob(r"C:\Program Files\WindowsApps\OpenAI.Codex_*\app\resources\codex.exe"), reverse=True),
              CODEX_CONHECIDO, shutil.which("codex")]:
        if c and Path(c).is_file():
            return c
    return None


def _vivo(pid: int | None) -> bool:
    if not pid:
        return False
    r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, errors="replace")
    return str(pid) in r.stdout


def ciclo(base: Path = BASE, repo: Path = REPO, gov: Path = GOV, agora: float | None = None,
          lancar=None, fila=None, vivo=_vivo) -> dict:
    """Decide e, se houver crédito oficial e candidatos, lança a execução destacada. Nunca espera o Codex."""
    agora = time.time() if agora is None else agora
    est_p = base / ESTADO
    estado = _ler(est_p, {"itens": {}})
    rodando = estado.get("execucao") or {}
    if rodando and vivo(rodando.get("pid")) and agora - rodando.get("inicio", 0) < TIMEOUT_CODEX_S + 1800:
        return {"estado": "em_execucao", "itens": rodando.get("itens")}
    if agora - estado.get("ultimo_lancamento", 0) < INTERVALO_S:
        return {"estado": "aguardando_intervalo"}
    if fila is None:
        sys.path.insert(0, str(repo))
        from dc.native import fila
    rows = fila.listar(SimpleNamespace(state=base / "estado"))
    itens = candidatos(base, repo, rows, estado, agora)
    if not itens:
        return {"estado": "sem_candidatos"}
    ok, motivo = credito_codex(gov, agora)
    if not ok:
        return {"estado": "sem_credito", "motivo": motivo, "candidatos": [i["criterio"] for i in itens]}
    wt = Path(os.environ.get("DC_ESCALA_WT", r"C:\dev\dc-ws-escala-auto"))
    if wt.exists():
        subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(wt)], capture_output=True)
        shutil.rmtree(wt, ignore_errors=True)
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "-q", "--detach", str(wt), "HEAD"], check=True, capture_output=True)
    (wt / "implementacoes").mkdir(exist_ok=True)
    (wt / "ESCALONAMENTO.md").write_text(_brief(itens), encoding="utf-8")
    (wt / "implementacoes" / "itens.json").write_text(json.dumps(itens, ensure_ascii=False, indent=1), encoding="utf-8")
    if lancar is None:
        def lancar(w):
            flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            return subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--executar", str(w)], cwd=str(repo),
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    creationflags=flags).pid
    pid = lancar(wt)
    for it in itens:
        ant = estado.setdefault("itens", {}).get(it["criterio"]) or {}
        estado["itens"][it["criterio"]] = {"ts": agora, "tentativas": ant.get("tentativas", 0) + 1, "etapa": it["etapa"]}
    estado.update(execucao={"pid": pid, "inicio": agora, "itens": [i["criterio"] for i in itens], "worktree": str(wt),
                            "credito": motivo}, ultimo_lancamento=agora)
    est_p.write_text(json.dumps(estado, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"estado": "lancado", "itens": [i["criterio"] for i in itens], "credito": motivo}


def executar(wt: Path, base: Path = BASE, repo: Path = REPO, gov: Path = GOV) -> dict:
    """Processo destacado: Codex no worktree -> integrador (oráculo original) -> registro -> limpeza."""
    log = wt / "implementacoes" / "codex_exec.log"
    exe = _codex_exe()
    rel: dict = {"inicio": time.time()}
    if exe is None:
        rel["erro"] = "codex.exe não encontrado"
    else:
        with open(log, "wb") as f:
            try:
                r = subprocess.run([exe, "exec", "--skip-git-repo-check", "--sandbox", "workspace-write", "-C", str(wt),
                                    "Leia ESCALONAMENTO.md na raiz e execute exatamente o que ele pede, tarefa por tarefa."],
                                   cwd=str(wt), stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT,
                                   timeout=TIMEOUT_CODEX_S)
                rel["codex_rc"] = r.returncode
            except subprocess.TimeoutExpired:
                rel["codex_rc"] = "timeout"
    (wt / "implementacoes" / "AUTOR").write_text("codex", encoding="utf-8")
    sys.path.insert(0, str(repo))
    from dc.native import fila
    from tools import integrar_implementacoes
    try:
        rel["integracao"] = integrar_implementacoes.integrar(wt, base, repo, fila, autor="codex")
    except Exception as e:  # noqa: BLE001 - registra e limpa mesmo assim
        rel["integracao"] = {"erro": f"{type(e).__name__}: {e}"}
    evid = base / "escalonamento_pago" / time.strftime("%Y%m%d-%H%M%S")
    evid.mkdir(parents=True, exist_ok=True)
    for nome in ("RELATORIO.md", "NAO_RESOLVIDAS.md", "codex_exec.log", "itens.json"):
        if (wt / "implementacoes" / nome).is_file():
            shutil.copy2(wt / "implementacoes" / nome, evid / nome)
    (evid / "resultado.json").write_text(json.dumps(rel, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    aceitas = (rel.get("integracao") or {}).get("aceitas") or []
    gov_py = gov / "gov.py"
    if gov_py.is_file():
        subprocess.run([sys.executable, "-I", str(gov_py), "direta", "--agente", "codex", "--motivo", "failed_delegation",
                        "--tarefa", f"escalonamento automatico: {len(aceitas)} aceitas de "
                                    f"{len(json.loads((wt / 'implementacoes' / 'itens.json').read_text('utf-8')))}",
                        "--evidencia", str(evid)], capture_output=True, timeout=60)
    est_p = base / ESTADO
    estado = _ler(est_p, {"itens": {}})
    estado.pop("execucao", None)
    estado.setdefault("historico", []).append({"ts": time.time(), "aceitas": aceitas, "evidencia": str(evid),
                                               "recusadas": list(((rel.get("integracao") or {}).get("recusadas") or {}))})
    estado["historico"] = estado["historico"][-30:]
    est_p.write_text(json.dumps(estado, ensure_ascii=False, indent=1), encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(wt)], capture_output=True)
    return rel


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--executar", metavar="WORKTREE")
    a = ap.parse_args(argv)
    if a.executar:
        print(json.dumps(executar(Path(a.executar)), ensure_ascii=False, default=str))
    else:
        print(json.dumps(ciclo(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
