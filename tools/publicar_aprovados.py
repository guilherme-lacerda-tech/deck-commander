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
import time
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dc.native.oraculo_isolado import simbolos_removidos  # noqa: E402

BASE = Path(os.environ.get("DC_RETOMADA_DIR", r"C:\dev\dc-consolida\work\retomada-local"))
REPO = Path(__file__).resolve().parents[1]


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=check)


def _no_head(repo: Path, rel: str) -> bytes | None:
    r = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=repo, capture_output=True)
    return r.stdout if r.returncode == 0 else None



def _sincronizar_slot(caminho: Path, head: str, sobras: Path, em_curso: set) -> str:
    """checkout --detach no slot. Cópias não rastreadas que bloqueiem (tentativas reprovadas de
    saídas já publicadas) vão para `sobras`, exceto a saída de tarefa em execução."""
    for _ in range(2):
        r = _git(caminho, "checkout", "-q", "--detach", head, check=False)
        if r.returncode == 0:
            return "ok"
        bloq = [l.strip() for l in r.stderr.splitlines() if l.startswith("	")]
        movidos = 0
        for rel_p in bloq:
            if rel_p in em_curso or not (caminho / rel_p).is_file():
                continue
            destino = sobras / time.strftime("%Y%m%d-%H%M%S") / rel_p
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(caminho / rel_p), str(destino))
            movidos += 1
        if not movidos:
            break
    return r.stderr.strip()[:200]

def _lf(b: bytes) -> bytes:
    return b.replace(b"\r\n", b"\n")


def _tarefas(fila, paths) -> list[dict]:
    return list(fila.listar(paths))


def _dep_publicada(etapa: str, concluidas: dict, repo: Path, consumidor: Path | None = None,
                   pontes: dict | None = None) -> bool:
    """Etapa (ou refação "<etapa>-rN") concluída e com a saída presente no HEAD; ou etapa satisfeita
    por rota substituta (ponte publicada que passou no oráculo original)."""
    ponte = (pontes or {}).get(etapa)
    if ponte and ponte.get("estado") == "ok":
        s = ponte["saida"]
        if _no_head(repo, s) is not None and (consumidor is None or _no_head(consumidor, s) is not None):
            return True
    for nome, t in concluidas.items():
        if nome == etapa or (nome.startswith(etapa + "-r") and nome[len(etapa) + 2:].isdigit()):
            saida = (t.get("orcamento") or {}).get("saida", "")
            if _no_head(repo, saida) is not None and (consumidor is None or _no_head(consumidor, saida) is not None):
                return True
    return False


def _suite_no_commit(base: Path, repo: Path, head: str, rodar_suite, extra: dict[str, bytes] | None = None) -> dict:
    """Suíte numa cópia do commit `head` (git archive) + `extra` (saída do candidato). Base e candidato rodam
    sobre o MESMO commit e o MESMO conjunto de testes: oráculo novo que o planejador commitar durante a
    validação não vira falsa regressão do candidato (13/12: 3 recusas falsas), e edições não commitadas de
    outras sessões no repositório de trabalho não entram em nenhum dos dois lados."""
    copia = base / "estado" / ("suite-candidato" if extra else "suite-head")
    shutil.rmtree(copia, ignore_errors=True)
    copia.mkdir(parents=True)
    tar = subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", head], capture_output=True, check=True).stdout
    import io, tarfile
    with tarfile.open(fileobj=io.BytesIO(tar)) as tf:
        tf.extractall(copia, filter="data")
    for rel_p, dados in (extra or {}).items():
        alvo = copia / rel_p
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_bytes(dados)
    try:
        return rodar_suite(copia)
    finally:
        shutil.rmtree(copia, ignore_errors=True)


def _base_suite(base: Path, repo: Path, rodar_suite, head: str | None = None) -> dict:
    """Falhas da suíte no commit `head` (antes do candidato), em cache por commit: só falha NOVA barra."""
    head = head or _git(repo, "rev-parse", "HEAD").stdout.strip()
    p = base / "estado" / "suite-base.json"
    try:
        c = json.loads(p.read_text(encoding="utf-8"))
        if c.get("head") == head:
            return c
    except (OSError, ValueError):
        pass
    # roda numa cópia do commit (git archive): não mexe no repositório de trabalho nem em edições em curso
    r = _suite_no_commit(base, repo, head, rodar_suite)
    r["head"] = head
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    return r


def _registrar_recusa(base: Path, t: dict, motivo: str) -> None:
    p = base / "estado" / "recusas-portao.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": time.time(), "etapa": t["etapa"], "id": t["id"], "motivo": motivo}, ensure_ascii=False) + "\n")


def _tirar_pendente(repo: Path, nome: str) -> bool:
    p = Path(repo) / "tests" / "oraculos_pendentes.txt"
    try:
        linhas = p.read_text("utf-8").splitlines()
    except OSError:
        return False
    novo = [l for l in linhas if l.strip() != nome]
    if novo == linhas:
        return False
    p.write_text("\n".join(novo) + "\n", "utf-8")
    return True


def publicar(base: Path, repo: Path, slots: dict[str, Path], fila, rodar_oraculo=None, rodar_suite=None) -> dict:
    paths = SimpleNamespace(state=base / "estado")
    if rodar_oraculo is None:
        from dc.native.oraculo_isolado import executar
        rodar_oraculo = lambda rp, oraculo: executar(rp, oraculo, 900).returncode == 0
    if rodar_suite is None:
        from dc.native.oraculo_isolado import suite as rodar_suite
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
        # Já publicado uma vez: nunca republicar. Senão um aprovado antigo desfaz integrações posteriores.
        if _git(repo, "log", "-1", "--format=%H", "--fixed-strings", "--grep", f"Publica {t['etapa']} (",
                check=False).stdout.strip():
            continue
        # Precedência (pedido do Codex 12/12): se o arquivo foi alterado no repositório DEPOIS da aprovação deste
        # candidato (integração manual revisada ou outra publicação), o candidato está superado: não sobrescreve.
        mudou = _git(repo, "log", "-1", "--format=%ct", "--", orc["saida"], check=False).stdout.strip()
        if mudou and float(mudou) > float(t.get("atualizado_em") or 0):
            rel.setdefault("superadas", []).append(t["etapa"])
            continue
        head_validado = _git(repo, "rev-parse", "HEAD").stdout.strip()  # base e candidato: este commit
        destino = repo / orc["saida"]
        anterior = destino.read_bytes() if destino.exists() else None
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
        removidos = simbolos_removidos(anterior, conteudo, orc["saida"]) if not orc.get("remocao_autorizada") else []
        motivo = f"removeria {', '.join(removidos[:8])}" if removidos else None
        if motivo is None and not rodar_oraculo(repo, orc["oraculo"]):
            motivo = "oráculo da tarefa falhou"
        depois = None
        if motivo is None and rodar_suite is not False:
            antes = _base_suite(base, repo, rodar_suite, head_validado)
            depois = _suite_no_commit(base, repo, head_validado, rodar_suite, {orc["saida"]: conteudo})
            novas = sorted(set(depois["falhas"]) - set(antes["falhas"]))
            if not depois["completo"] or novas:
                motivo = "suíte completa: " + (", ".join(novas[:6]) if novas else "não terminou: " + depois["resumo"][-200:])
        if motivo is None:
            _git(repo, "add", orc["saida"])
            # tarefa concluída: o oráculo sai da lista de pendentes e passa a ser regressão obrigatória do portão
            if _tirar_pendente(repo, Path(orc["oraculo"]).name):
                _git(repo, "add", "tests/oraculos_pendentes.txt")
            if _git(repo, "diff", "--cached", "--quiet", check=False).returncode == 0:
                continue  # conteúdo já publicado (diferença só de fim de linha)
            autor = autor_da_tarefa(t)
            _git(repo, "commit", "-q", "-m", mensagem_publicacao(t, orc, autor))
            rel["publicadas"].append(t["etapa"])
            pai = _git(repo, "rev-parse", "HEAD~1", check=False).stdout.strip()
            if depois is not None and pai == head_validado:  # "depois" só é a base do novo HEAD sem commit no meio
                (base / "estado" / "suite-base.json").write_text(json.dumps(
                    {**depois, "head": _git(repo, "rev-parse", "HEAD").stdout.strip()}, ensure_ascii=False), encoding="utf-8")
            rel["publicadas_saidas"].append(orc["saida"])
        else:  # rollback automático do arquivo; o motivo volta ao planejador como falha real
            if anterior is None:
                destino.unlink()
            else:
                destino.write_bytes(anterior)
            rel["recusadas"].append(t["etapa"])
            rel.setdefault("motivos", {})[t["etapa"]] = motivo
            _registrar_recusa(base, t, motivo)
    pontes_p = base / "pontes.json"
    pontes = json.loads(pontes_p.read_text(encoding="utf-8")) if pontes_p.exists() else {}
    rel["pontes"] = []
    por_base: dict[str, dict] = {}
    for t in tarefas:
        b = t["etapa"].rsplit("-r", 1)[0] if t["etapa"].rsplit("-r", 1)[-1].isdigit() else t["etapa"]
        por_base.setdefault(b, t)
    for t in tarefas:
        orc = t.get("orcamento") or {}
        if t.get("estado") != "CONCLUIDA" or not orc.get("substitui_final") or _no_head(repo, orc["saida"]) is None:
            continue
        for velha in orc.get("substitui") or []:
            if velha in pontes or velha not in por_base:
                continue
            vorc = por_base[velha].get("orcamento") or {}
            if any(x["estado"] == "CONCLUIDA" and x["etapa"].startswith(velha) for x in tarefas):
                pontes[velha] = {"estado": "dispensada", "por": t["etapa"], "saida": vorc.get("saida")}
                continue
            alvo = repo / vorc["saida"]
            if _no_head(repo, vorc["saida"]) is not None:
                pontes[velha] = {"estado": "conflito", "por": t["etapa"], "saida": vorc["saida"]}
                continue
            modulo = orc["saida"][:-3].replace("/", ".")
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.write_text(_ponte(velha, t["etapa"], modulo), encoding="utf-8")
            if rodar_oraculo(repo, vorc["oraculo"]):
                _git(repo, "add", vorc["saida"])
                _git(repo, "commit", "-q", "-m", f"Ponte {velha} -> {t['etapa']} (oráculo original {vorc['oraculo']})")
                pontes[velha] = {"estado": "ok", "por": t["etapa"], "saida": vorc["saida"]}
                rel["publicadas"].append(f"ponte:{velha}")
                rel["publicadas_saidas"].append(vorc["saida"])
            else:
                alvo.unlink()
                pontes[velha] = {"estado": "oraculo_original_falhou", "por": t["etapa"], "saida": vorc["saida"]}
            rel["pontes"].append({velha: pontes[velha]["estado"]})
    if rel["pontes"]:
        pontes_p.write_text(json.dumps(pontes, ensure_ascii=False, indent=1), encoding="utf-8")
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    em_curso = {(t.get("orcamento") or {}).get("saida") for t in tarefas if t.get("estado") == "EM_EXECUCAO"}
    for nome, caminho in slots.items():
        caminho = Path(caminho)
        if caminho.resolve() == repo.resolve():
            continue
        if not rel["publicadas"] and _git(caminho, "rev-parse", "HEAD", check=False).stdout.strip() == head:
            continue
        rel["slots"][nome] = _sincronizar_slot(caminho, head, base / "slot_sobras" / nome, em_curso)
    if (base / "drenagem.json").exists():  # drenagem em curso: não retomar nada (ela retoma ao fim)
        return rel
    concluidas = {t["etapa"]: t for t in tarefas if t.get("estado") == "CONCLUIDA"}
    for t in _tarefas(fila, paths):
        dep = (t.get("orcamento") or {}).get("depende") or []
        if t.get("estado") != "PAUSADA" or not dep:
            continue
        consumidor = slots.get(t.get("recurso_preferido") or "")
        prontas = all(_dep_publicada(e, concluidas, repo, Path(consumidor) if consumidor else None, pontes)
                      for e in dep)
        if prontas:
            fila.retomar(paths, t["id"])
            rel["retomadas"].append(t["etapa"])
    return rel


AUTORES = {"chatgpt": "ChatGPT", "codex": "Codex", "claude": "Claude"}


def autor_da_tarefa(t: dict) -> str | None:
    """IA paga/externa que produziu a implementação (None = IA local ou nuvem gratuita do worker)."""
    a = t.get("autor_impl")
    if a in AUTORES:
        return a
    w = t.get("worker") or ""
    if w == "chatgpt-impl":
        return "chatgpt"
    if w.startswith("impl-") and w[5:] in AUTORES:
        return w[5:]
    return None


def mensagem_publicacao(t: dict, orc: dict, autor: str | None) -> str:
    """Assunto "Publica <etapa> (<quem>, oráculo ...)" (formato lido pela governança e pelo painel)
    + trailer Implementado-por com a IA real."""
    quem = f"implementação {AUTORES[autor]}" if autor else f"IA local {orc.get('modelo')}"
    return (f"Publica {t['etapa']} ({quem}, oráculo {orc['oraculo']})\n\n"
            f"Implementado-por: {autor or orc.get('modelo')}")


def _ponte(velha: str, nova: str, modulo: str) -> str:
    """Módulo antigo que reexporta a rota substituta (inclusive helpers com _)."""
    return (f'"""Ponte: {velha} satisfeita pela rota {nova} ({modulo})."""\n'
            "import importlib as _importlib\n\n"
            f'_m = _importlib.import_module("{modulo}")\n'
            "globals().update({k: v for k, v in vars(_m).items() if not k.startswith('__')})\n")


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

