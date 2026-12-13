"""Integra um pacote de implementações completas (RESPOSTA_CHATGPT_NN_IMPLEMENTACOES) na fila.

Layout esperado no staging: implementacoes/<etapa>/<caminho da saída> (um .py por etapa).
Para cada etapa:
1. a etapa tem de existir na fila, não estar concluída e não ter tentativa EM_EXECUCAO;
2. o arquivo tem de ser exatamente a `saida` da etapa e passar na checagem estática
   (sem rede, subprocess, exec/eval, ctypes...);
3. num worktree isolado (HEAD do repo + implementações já aceitas deste pacote) roda o
   oráculo ORIGINAL intacto;
4. se passar: copia para aprovados/<id>/<saida>, marca a tarefa mais recente da etapa CONCLUIDA
   (worker "chatgpt-impl") e CANCELA as outras tentativas pendentes/pausadas. O publicador do
   supervisor faz o resto (oráculo no repo, commit, ponte, slots, dependentes).
Etapas são tentadas em ordem de dependência, repetindo enquanto houver progresso.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

BASE = Path(r"C:\dev\dc-consolida\work\retomada-local")
REPO = Path(r"C:\dev\dc-retomada")

MODULOS_PROIBIDOS = {"subprocess", "socket", "urllib", "http", "ftplib", "smtplib", "ctypes",
                     "multiprocessing", "asyncio", "requests", "importlib", "shutil", "webbrowser"}
CHAMADAS_PROIBIDAS = {"exec", "eval", "compile", "__import__", "system", "popen", "spawnl",
                      "spawnv", "startfile", "execv", "execl", "rmtree", "remove", "unlink"}


def _base(etapa: str) -> str:
    return re.sub(r"-r\d+$", "", etapa)


def checar_codigo(fonte: str) -> list[str]:
    """Problemas da checagem estática (lista vazia = ok)."""
    try:
        arv = ast.parse(fonte)
    except SyntaxError as e:
        return [f"sintaxe: {e}"]
    probs = []
    for n in ast.walk(arv):
        if isinstance(n, ast.Import):
            nomes = [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            nomes = [n.module or ""]
        else:
            nomes = []
        for nome in nomes:
            if nome.split(".")[0] in MODULOS_PROIBIDOS:
                probs.append(f"import proibido: {nome}")
        if isinstance(n, ast.Call):
            f = n.func
            nome = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
            if nome in CHAMADAS_PROIBIDAS:
                probs.append(f"chamada proibida: {nome}")
    return probs


def achados_novos(fonte: str, anterior: str | None) -> list[str]:
    """Só o que a implementação ACRESCENTA: chamadas/imports que já existiam no arquivo do HEAD não barram
    (13/12: 3 entregas corretas foram recusadas por subprocess/shutil/unlink pré-existentes no módulo)."""
    novos = checar_codigo(fonte)
    if anterior is None or any(p.startswith("sintaxe") for p in novos):
        return novos
    restantes = list(checar_codigo(anterior))
    fica = []
    for p in novos:
        if p in restantes:
            restantes.remove(p)
        else:
            fica.append(p)
    return fica


AUTORES = {"chatgpt": "ChatGPT", "codex": "Codex", "claude": "Claude"}


def worker_de(autor: str) -> str:
    """Quem produziu a implementação, gravado na tarefa (o portão põe no commit e a governança lê dali)."""
    return "chatgpt-impl" if autor == "chatgpt" else f"impl-{autor}"


def _git(cwd, *a, check=True):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=check)


def _oraculo_padrao(cwd: Path, oraculo: str) -> tuple[bool, str]:
    from dc.native.oraculo_isolado import executar
    r = executar(cwd, oraculo, 600)
    return r.returncode == 0, (r.stdout + r.stderr)[-1500:]


def integrar(staging: Path, base: Path, repo: Path, fila, rodar_oraculo=_oraculo_padrao,
             revisadas: dict[str, str] | None = None, autor: str | None = None) -> dict:
    """`revisadas`: etapa -> justificativa da revisão manual que libera os achados estáticos.
    `autor`: IA que produziu o pacote (chatgpt, codex, claude); sem ele, lê implementacoes/AUTOR; padrão chatgpt."""
    revisadas = revisadas or {}
    paths = SimpleNamespace(state=base / "estado")
    rel = {"aceitas": [], "recusadas": {}, "puladas": {}, "liberadas_por_revisao": {}}
    raiz = staging / "implementacoes"
    if autor is None:
        autor_p = raiz / "AUTOR"
        autor = autor_p.read_text(encoding="utf-8").strip().lower() if autor_p.is_file() else "chatgpt"
    if autor not in AUTORES:
        raise ValueError(f"autor desconhecido: {autor} (use {', '.join(AUTORES)})")
    candidatas = {}
    for pasta in sorted(p for p in raiz.iterdir() if p.is_dir()):
        arqs = [f for f in pasta.rglob("*") if f.is_file()]
        candidatas[pasta.name] = arqs
    tarefas = fila.listar(paths)
    por_base: dict[str, list[dict]] = {}
    for t in tarefas:
        por_base.setdefault(_base(t["etapa"]), []).append(t)

    pend = {}
    for etapa, arqs in candidatas.items():
        ts = por_base.get(etapa)
        if not ts:
            rel["puladas"][etapa] = "etapa não está na fila"
            continue
        if any(t["estado"] == "CONCLUIDA" for t in ts):
            rel["puladas"][etapa] = "já concluída"
            continue
        if any(t["estado"] == "EM_EXECUCAO" for t in ts):
            rel["puladas"][etapa] = "tentativa em execução; tentar no próximo ciclo"
            continue
        orc = max(ts, key=lambda t: t["criado_em"]).get("orcamento") or {}
        saida = orc.get("saida")
        rels = [f.relative_to(raiz / etapa).as_posix() for f in arqs]
        if rels != [saida] or not saida.endswith(".py"):
            rel["recusadas"][etapa] = f"arquivos {rels} != saída {saida}"
            continue
        head_txt = _git(repo, "show", f"HEAD:{saida}", check=False)
        probs = achados_novos(arqs[0].read_text(encoding="utf-8"),
                              head_txt.stdout if head_txt.returncode == 0 else None)
        if probs and etapa in revisadas:
            rel["liberadas_por_revisao"][etapa] = {"achados": sorted(set(probs)), "revisao": revisadas[etapa]}
        elif probs:
            rel["recusadas"][etapa] = "; ".join(probs)
            continue
        pend[etapa] = (arqs[0], orc)

    tmp = Path(tempfile.mkdtemp(prefix="dc-impl-"))
    wt = tmp / "wt"
    _git(repo, "worktree", "add", "-q", "--detach", str(wt), "HEAD")
    try:
        progresso = True
        while pend and progresso:
            progresso = False
            for etapa in list(pend):
                arq, orc = pend[etapa]
                deps = [_base(e) for e in orc.get("depende") or []]
                if any(d in pend for d in deps):
                    continue  # espera a dependência deste pacote ser aceita primeiro
                destino = wt / orc["saida"]
                anterior = destino.read_bytes() if destino.exists() else None
                destino.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(arq, destino)
                ok, saida_txt = rodar_oraculo(wt, orc["oraculo"])
                del pend[etapa]
                progresso = True
                if not ok:
                    if anterior is None:
                        destino.unlink()
                    else:
                        destino.write_bytes(anterior)
                    rel["recusadas"][etapa] = "oráculo original reprovou: " + saida_txt[-300:]
                    continue
                rel["aceitas"].append(etapa)
        for etapa in pend:
            rel["recusadas"][etapa] = "dependência do pacote não foi aceita"
    finally:
        _git(repo, "worktree", "remove", "--force", str(wt), check=False)
        shutil.rmtree(tmp, ignore_errors=True)

    if rel["aceitas"]:
        agora = time.time()
        metricas = []

        def marcar(tarefas):  # sob a trava da fila: um slot pode estar reservando no mesmo instante
            for etapa in list(rel["aceitas"]):
                ts = [t for t in tarefas if _base(t["etapa"]) == etapa]
                if any(t["estado"] in ("EM_EXECUCAO", "CONCLUIDA") for t in ts):
                    rel["aceitas"].remove(etapa)
                    rel["puladas"][etapa] = "mudou de estado durante a validação"
                    continue
                alvo = max(ts, key=lambda t: t["criado_em"])
                orc = alvo["orcamento"]
                ap = base / "aprovados" / alvo["id"] / orc["saida"]
                ap.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(raiz / etapa / orc["saida"], ap)
                for t in ts:
                    if t is alvo:
                        t.update(estado="CONCLUIDA", worker=worker_de(autor), autor_impl=autor, erro=None,
                                 lease_ate=None, atualizado_em=agora)
                    elif t["estado"] in ("PENDENTE", "PAUSADA"):
                        t.update(estado="CANCELADA", atualizado_em=agora,
                                 erro="dispensada: implementação revisada aprovada no oráculo original")
                metricas.append({"ts": agora, "tipo": "ia_codigo",
                                 "equipamento": "nuvem" if autor == "chatgpt" else "pago",
                                 "modelo": worker_de(autor), "backend": "pacote", "autor": autor, "tarefa": alvo["id"],
                                 "etapa": alvo["etapa"], "passou": True, "duracao_s": 0,
                                 "inferencia_s": None, "tokens_saida": None, "teste": orc["oraculo"]})

        fila.atualizar(paths, marcar)
        with open(base / "metricas.jsonl", "a", encoding="utf-8") as m:
            for linha in metricas:
                m.write(json.dumps(linha, ensure_ascii=False) + "\n")
    return rel


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("staging")
    ap.add_argument("--autor", choices=sorted(AUTORES), default=None,
                    help="IA que produziu as implementações (padrão: implementacoes/AUTOR ou chatgpt)")
    ap.add_argument("--revisado", action="append", default=[], metavar="ETAPA=JUSTIFICATIVA",
                    help="libera achados estáticos de uma etapa revisada manualmente")
    a = ap.parse_args(argv)
    revisadas = dict(r.split("=", 1) for r in a.revisado)
    sys.path.insert(0, str(REPO))
    from dc.native import fila
    rel = integrar(Path(a.staging), BASE, REPO, fila, revisadas=revisadas, autor=a.autor)
    print(json.dumps(rel, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


def tentar_pendentes(base: Path = BASE, repo: Path = REPO, fila=None, rodar_oraculo=_oraculo_padrao) -> dict:
    """Reintegra implementações que aguardavam dependência (base/implementacoes_pendentes.json:
    [{"staging": ..., "etapa": ..., "revisao": opcional}]). Só tenta quando todas as dependências da
    etapa estão concluídas; remove da lista quando a etapa conclui."""
    ctl = base / "implementacoes_pendentes.json"
    if not ctl.exists():
        return {}
    if fila is None:
        sys.path.insert(0, str(repo))
        from dc.native import fila
    pend = json.loads(ctl.read_text(encoding="utf-8"))
    tarefas = fila._ler(SimpleNamespace(state=base / "estado"))
    conc = {_base(t["etapa"]) for t in tarefas if t["estado"] == "CONCLUIDA"}
    rel, resto = {}, []
    for p in pend:
        if p["etapa"] in conc:
            continue
        ts = [t for t in tarefas if _base(t["etapa"]) == p["etapa"]]
        deps = {_base(e) for t in ts for e in (t.get("orcamento") or {}).get("depende") or []}
        if not ts or not deps <= conc:
            resto.append(p)
            continue
        tmp = Path(tempfile.mkdtemp(prefix="dc-pend-"))
        try:
            origem = Path(p["staging"]) / "implementacoes" / p["etapa"]
            shutil.copytree(origem, tmp / "implementacoes" / p["etapa"])
            revisadas = {p["etapa"]: p["revisao"]} if p.get("revisao") else None
            r = integrar(tmp, base, repo, fila, rodar_oraculo, revisadas=revisadas)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        rel[p["etapa"]] = "aceita" if p["etapa"] in r["aceitas"] else r["recusadas"].get(p["etapa"]) or r["puladas"].get(p["etapa"])
        if p["etapa"] not in r["aceitas"]:
            resto.append(p)
    ctl.write_text(json.dumps(resto, ensure_ascii=False, indent=1), encoding="utf-8")
    return rel
