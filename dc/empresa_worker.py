"""Worker persistente da Empresa Virtual.

Executa exclusivamente a fila organizacional. Uma tarefa só é concluída se a
ação autorizada produzir evidência JSON verificável e o gate passar. Texto de
modelo é insumo auxiliar, nunca prova de conclusão.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import time
import urllib.request
import tempfile
import shutil
import difflib
import threading
from pathlib import Path

from .arquivo_json import gravar, ler
from .paths import get_paths
from .empresa_virtual import catalogo
from . import empresa_lab
from . import empresa_gates
from .lock import LockTimeout, OperationLock


def arquivos(paths):
    root = paths.state / "empresa-virtual" / "worker"
    return root, root / "fila.json", root / "heartbeat.json", root / "worker.log"


def log(path: Path, event: str, **data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"em": time.time(), "evento": event, **data}, ensure_ascii=False) + "\n")


def _task(task_id, action, responsavel, criterion, *, limit=2):
    return {"id": task_id, "acao": action, "estado": "PENDENTE", "responsavel": responsavel,
            "criterio": criterion, "limite_tentativas": limit, "tentativas": 0, "evidencias": []}


def tarefas_iniciais():
    return [
        _task("EV-001", "pytest_nucleo", "G03", "núcleo passa"),
        _task("EV-002", "pytest_pilotos", "G06", "pilotos passam"),
        _task("EV-003", "integridade_catalogo", "C04", "hash do catálogo"),
        _task("EV-004", "bloqueios_externos", "C01", "bloqueios registrados"),
        _task("EV-005", "qualificar_modelo_local", "B13/C01", "modelo local analisado e gate executado"),
        _task("EV-006", "qualificar_contrato_organizacional", "A02/G03", "contratos e gates passam"),
        _task("EV-007", "qualificar_modelo_local", "B13/C01", "modelo não determina aprovação"),
        _task("EV-008", "qualificar_contrato_organizacional", "A02/G03", "roteamento e gate independentes"),
        _task("EV-009", "org_piloto_software", "A02/B02/G02", "ciclo software completo"),
        _task("EV-010", "org_piloto_jogo", "D31/E09/F05/G10", "gameplay/save/benchmark"),
        _task("EV-011", "org_piloto_bloqueio", "C01/C02/G04", "hipótese e experimento"),
        _task("EV-012", "org_auditoria_adversarial", "G02/G03/G05", "detecta defeito e aceita limpo"),
        _task("EV-013", "org_requalificacao", "B13/C01/G03", "caso novo após falha"),
        _task("EV-014", "org_reutilizacao", "C03/D15/D31/G04", "segunda fixture independente"),
        _task("EV-015", "org_continuidade_chefe", "A03/B11/G07", "fila local sem chefe"),
        _task("EV-016", "org_concorrencia_recursos", "B11/A06/G07", "leases e GPU sem conflito"),
        _task("EV-017", "org_recuperacao", "B08/B11/G02", "restart e rollback"),
        _task("EV-018", "comparacao_metodologias", "A04/A06/G04", "A/B/C/D com métricas"),
        _task("EV-019", "qualificacao_122", "A04/C04/G03", "aptidão prática LAB por competência"),
        _task("EV-020", "bases_conhecimento", "C02/C04/C03", "proveniência e transferência"),
        _task("EV-021", "auditoria_final", "G01/G04/G05", "evidência e gates independentes"),
        _task("EV-022", "certificacao_final", "G01/G23", "depende dos gates anteriores"),
        _task("EV-023", "claude_handoff_real", "A03/G04", "execução Claude real", limit=1),
        _task("EV-024", "avaliacao_visual_independente", "G08/G09", "runner visual independente", limit=1),
        _task("EV-025", "validacao_alvo_deck", "B05/G21/G20", "medição física sem produto", limit=1),
    ]


def inicializar(paths):
    root, fila, hb, logfile = arquivos(paths)
    root.mkdir(parents=True, exist_ok=True)
    if not fila.exists():
        gravar(fila, {"schema": "empresa-worker.v2", "produto": "SUSPENSO", "tarefas": tarefas_iniciais()})
    return root, fila, hb, logfile


def _run(args, repo, timeout=120):
    started = time.monotonic()
    result = subprocess.run(args, cwd=repo, capture_output=True, text=True, timeout=timeout)
    return result, round(time.monotonic() - started, 3)


def _pytest(repo, *targets):
    return _run(["py", "-3.12", "-m", "pytest", "-q", *targets], repo)


def _completed(stdout, stderr="", code=0, duration=0.0, *, checks=(), blocked=False):
    return {"ok": code == 0 and not blocked, "blocked": blocked, "code": code, "stdout": stdout,
            "stderr": stderr, "duration_s": duration, "checks": list(checks)}


def _limpar_terminal(text: str) -> str:
    """Renderiza o subconjunto CSI usado pelo cliente Ollama no stdout JSON."""
    output, offset = [], 0
    token = re.compile(r"\x1b\[([0-9;]*)([A-Za-z])")
    for found in token.finditer(text):
        output.append(text[offset:found.start()])
        count = int((found.group(1) or "1").split(";", 1)[0] or "1")
        if found.group(2) == "D":
            joined = "".join(output)
            output = [joined[:-count] if count else joined]
        # K, G and other CSI controls change presentation, not JSON content.
        offset = found.end()
    output.append(text[offset:])
    return "".join(output)


def _model_local(repo):
    prompt = (
        "Você é consultor local para uma fixture Python. Responda SOMENTE JSON com as chaves "
        "diagnostico, mudanca, validacao. Não mencione Flask, endpoints ou arquitetura web. "
        "A tarefa é confirmar que uma função pura soma dois inteiros e que pytest deve verificá-la."
    )
    result, duration = _run(["ollama", "run", "qwen2.5-coder:7b", "--format", "json", prompt], repo, timeout=180)
    # Ollama escreve cursores ANSI de progresso mesmo com --format json. É
    # preciso renderizá-los (e não apenas removê-los), pois alguns sobrescrevem
    # caracteres no meio das strings JSON.
    text = _limpar_terminal(result.stdout).strip()
    try:
        # O renderer de terminal pode inserir quebra visual dentro da string
        # JSON. strict=False aceita somente esse controle; a estrutura, as
        # três chaves e o gate pytest continuam obrigatórios abaixo.
        proposal = json.loads(text, strict=False)
        valid = (isinstance(proposal, dict) and {"diagnostico", "mudanca", "validacao"} <= set(proposal)
                 and all(isinstance(proposal[k], str) and proposal[k].strip() for k in proposal)
                 and not re.search(r"flask|endpoint|sql injection", text, re.I))
    except json.JSONDecodeError:
        valid = False
    test, test_duration = _pytest(repo, "tests/test_empresa_virtual.py")
    checks = ["modelo_json_estrito" if valid else "modelo_rejeitado", "gate_pytest"]
    return _completed(text, result.stderr + test.stderr, 0 if result.returncode == 0 and valid and test.returncode == 0 else 1,
                      duration + test_duration, checks=checks)


def _perfis_da_tarefa(task: dict) -> list[dict]:
    """Resolve os participantes antes de qualquer inferência; IDs são contrato."""
    ids = [item.strip() for item in re.split(r"[/,]", task.get("responsavel", "")) if item.strip()]
    known = {profile["id"]: profile for profile in catalogo()["perfis"]}
    if not ids or any(identifier not in known for identifier in ids):
        raise ValueError("participante ausente ou desconhecido")
    return [known[identifier] for identifier in ids]


def _hashes(root: Path, allowed: set[str]) -> dict[str, str]:
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in sorted(allowed) if (root / name).is_file()}


def _aplicar_patch_isolado(workspace: Path, patch: str, allowed: set[str], *, can_write: bool) -> dict:
    """Aplica apenas modificações textuais em arquivos regulares existentes, em staging fora do repo.
    Não executa o código produzido. Não autoriza testes, criação, exclusão ou renomeação.
    """
    if not can_write: raise PermissionError("sem permissão de escrita")
    if not isinstance(patch, str) or len(patch) > 200000: raise ValueError("patch inválido")
    lines = patch.splitlines()
    if not lines or any(line.startswith(("diff --git", "index ", "rename ", "copy ", "new file", "deleted file", "GIT binary", "old mode", "new mode")) for line in lines):
        raise ValueError("somente unified diff textual simples")
    # Parse strict hunk lengths: a source line beginning with --- is not a header.
    changed = []; i = 0
    while i < len(lines):
        if not lines[i].startswith("--- a/") or i+1 >= len(lines) or not lines[i+1].startswith("+++ b/"):
            raise ValueError("cabeçalho inválido")
        old = lines[i][6:]; new = lines[i+1][6:]; i += 2
        if old != new or new not in allowed or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", new):
            raise PermissionError("arquivo fora do escopo")
        if new.startswith("test_") or new in {"conftest.py", "agent.patch"} or new.endswith("_test.py"):
            raise PermissionError("testes e controle não são editáveis")
        target = workspace / new
        if target.is_symlink() or not target.is_file() or target.resolve().parent != workspace.resolve():
            raise PermissionError("arquivo não regular ou fora do workspace")
        changed.append(new); count = 0
        while i < len(lines) and lines[i].startswith("@@ "):
            match = re.match(r"^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@", lines[i])
            if not match: raise ValueError("hunk inválido")
            left, right = (int(x) if x is not None else 1 for x in match.groups()); i += 1; count += 1
            while left or right:
                if i >= len(lines) or not lines[i] or lines[i][0] not in " +-": raise ValueError("hunk truncado")
                kind = lines[i][0]; left -= kind in " -"; right -= kind in " +"; i += 1
                if left < 0 or right < 0: raise ValueError("tamanho de hunk inválido")
            if i < len(lines) and lines[i] == r"\ No newline at end of file": i += 1
        if not count: raise ValueError("diff sem hunk")
    if len(set(changed)) != len(changed): raise ValueError("arquivo repetido")
    before = _hashes(workspace, set(changed))
    with tempfile.TemporaryDirectory(prefix="dc-patch-") as temp:
        staging = Path(temp)
        for name in changed: shutil.copy2(workspace / name, staging / name)
        patch_file = staging / "agent.patch"; patch_file.write_bytes((patch.rstrip("\n")+"\n").encode())
        # Arquivos criados por Path.write_text no Windows podem estar em CRLF;
        # preserva os bytes do staging para o diff LF do agente.
        for name in changed:
            candidate = staging / name
            candidate.write_bytes(candidate.read_bytes().replace(b"\r\n", b"\n"))
        check, _ = _run(["git", "-c", "core.autocrlf=false", "apply", "--check", str(patch_file)], staging)
        if check.returncode: raise ValueError(check.stderr[-600:])
        applied, _ = _run(["git", "-c", "core.autocrlf=false", "apply", str(patch_file)], staging)
        if applied.returncode: raise ValueError(applied.stderr[-600:])
        after = _hashes(staging, set(changed))
        if before == after: raise ValueError("patch sem mudança")
        if _hashes(workspace,set(changed)) != before: raise ValueError("workspace mudou durante staging")
        for name in changed: shutil.copy2(staging / name, workspace / name)
    return {"patch": patch, "before": before, "after": after, "changed": changed}


def _invocar_ollama(profile: dict, task: dict, prompt: str, *, model="qwen2.5-coder:7b") -> dict:
    """Invocação estruturada, registrada por perfil; não aceita ferramenta fora do contrato."""
    allowed = ["leitura_fixture", "pytest_isolado"]
    if "W" in profile["permissoes"]:
        allowed.append("patch_workspace_descartavel")
    if "O" in profile["permissoes"]:
        allowed.append("oraculo_independente")
    body = {"model": model, "stream": False, "options": {"temperature": 0},
            "format": {"type": "object", "properties": {"diagnostico": {"type": "string"}, "patch": {"type": "string"}, "validacao": {"type": "string"}}, "required": ["diagnostico", "patch", "validacao"]},
            "messages": [{"role": "system", "content": f"Perfil {profile['id']} ({profile['papel']}). Missão: {profile['missao']}. Conhecimento: {','.join(profile['conhecimento'])}. Permissões: {','.join(profile['permissoes'])}. Ferramentas permitidas: {','.join(allowed)}. Não use arquitetura fora do escopo."}, {"role": "user", "content": prompt}]}
    started = time.monotonic()
    request = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=json.dumps(body, ensure_ascii=False).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=180) as response:
        raw = response.read().decode("utf-8")
    envelope = json.loads(raw); content = envelope.get("message", {}).get("content", "")
    proposal = json.loads(content)
    if not isinstance(proposal, dict) or not all(isinstance(proposal.get(key), str) for key in ("diagnostico", "patch", "validacao")):
        raise ValueError("schema de resposta do agente inválido")
    return {"profile": profile["id"], "role": profile["papel"], "model": model, "runner": "ollama-api-chat-0.40.7", "allowed_tools": allowed, "task_context": {"id": task["id"], "action": task["acao"], "criterion": task.get("criterio"), "dependencies": task.get("dependencias", [])}, "raw": raw, "proposal": proposal, "duration_s": round(time.monotonic() - started, 3)}


def executar(task: dict, repo: Path, fila: dict | None = None):
    """Despacho explícito: cada ação tem executor, gate e evidência observável."""
    acao = task["acao"]
    if acao in empresa_gates.ACOES:  # 05/12 AUD-011: gates reais no lugar das ações estáticas
        return empresa_gates.executar_gate(task, repo, fila)
    profiles = _perfis_da_tarefa(task)
    if acao == "prova_colaboracao_lab":
        return empresa_lab.team_pilot(task, profiles, repo)
    if acao == "prova_vertical_lab":
        if len(profiles) != 1:
            return _completed("uma prova deve identificar um único perfil", code=1)
        return empresa_lab.run_task(task, profiles[0], repo)
    if acao not in {"pytest_nucleo", "pytest_pilotos", "integridade_catalogo", "qualificar_contrato_organizacional", "org_piloto_software", "org_piloto_jogo", "org_piloto_bloqueio", "org_reutilizacao", "org_continuidade_chefe", "org_concorrencia_recursos", "org_recuperacao", "bases_conhecimento", "org_auditoria_adversarial"}:
        return _completed("PENDENCIA_INTERNA: ação ainda sem gate específico; não constitui certificação", blocked=True, checks=["pendencia_interna"])
    if acao == "pytest_nucleo":
        result, duration = _pytest(repo, "tests/test_empresa_virtual.py")
        return _completed(result.stdout, result.stderr, result.returncode, duration, checks=["pytest_nucleo"])
    if acao == "pytest_pilotos":
        targets = ("work/org-pilots/piloto-a/test_publico.py", "work/org-pilots/piloto-a/oraculo_reservado.py",
                   "work/org-pilots/piloto-a/test_ui_fixture.py", "work/org-pilots/piloto-b/test_game.py",
                   "work/org-pilots/piloto-c/test_experimento.py", "work/org-pilots/reuso/test_tempo.py")
        result, duration = _pytest(repo, *targets)
        return _completed(result.stdout, result.stderr, result.returncode, duration, checks=["pytest_pilotos"])
    if acao == "integridade_catalogo":
        digest = hashlib.sha256((repo / "config/empresa/perfis.json").read_bytes()).hexdigest()
        return _completed(digest, checks=["sha256_catalogo"])
    if acao == "qualificar_contrato_organizacional":
        result, duration = _pytest(repo, "tests/test_empresa_virtual.py")
        return _completed(result.stdout, result.stderr, result.returncode, duration, checks=["regressao_contratos_fixture"])

    tests = {
        "org_piloto_software": ("work/org-pilots/piloto-a/test_publico.py", "work/org-pilots/piloto-a/oraculo_reservado.py", "work/org-pilots/piloto-a/test_ui_fixture.py"),
        "org_piloto_jogo": ("work/org-pilots/piloto-b/test_game.py",),
        "org_piloto_bloqueio": ("work/org-pilots/piloto-c/test_experimento.py",),
        "org_reutilizacao": ("work/org-pilots/reuso/test_tempo.py",),
        "org_continuidade_chefe": ("tests/test_empresa_virtual.py",),
        "org_concorrencia_recursos": ("tests/test_empresa_virtual.py",),
        "org_recuperacao": ("tests/test_empresa_virtual.py",),
        "bases_conhecimento": ("tests/test_empresa_virtual.py",),
    }
    if acao in tests:
        result, duration = _pytest(repo, *tests[acao])
        return _completed(result.stdout, result.stderr, result.returncode, duration, checks=["regressao_fixture", acao])
    if acao == "org_auditoria_adversarial":
        result, duration = _pytest(repo, "tests/test_empresa_virtual.py")
        return _completed(result.stdout, result.stderr, result.returncode, duration, checks=["regressao_adversarial_fixture"])
    return _completed("ação desconhecida", code=1)


def _evidence(root: Path, task: dict, result: dict) -> dict:
    directory = root / "evidencias"; directory.mkdir(parents=True, exist_ok=True)
    safe_id = task["id"].replace("/", "-") + "-" + str(time.time_ns())
    output = (result.get("stdout") or "") + ("\nSTDERR:\n" + result.get("stderr", "") if result.get("stderr") else "")
    output_path = directory / f"{safe_id}.stdout.txt"; output_path.write_text(output, "utf-8")
    record = {"schema": "empresa-evidence.v1", "task": task["id"], "action": task["acao"],
              "responsavel": task.get("responsavel"), "criteria": task.get("criterio"), "started_at": task["iniciado_em"],
              "finished_at": time.time(), "returncode": result["code"], "outcome": "BLOCKED" if result.get("blocked") else ("PASS" if result["ok"] else "FAIL"),
              "checks": result.get("checks", []), "duration_s": result.get("duration_s", 0.0),
              "stdout_file": str(output_path), "stdout_sha256": hashlib.sha256(output_path.read_bytes()).hexdigest()}
    if result.get("lab_evidence"):
        lab_path = Path(result["lab_evidence"])
        record["lab_evidence"] = str(lab_path)
        record["lab_sha256"] = hashlib.sha256(lab_path.read_bytes()).hexdigest()
    path = directory / f"{safe_id}.json"; gravar(path, record)
    record["file"] = str(path); record["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    return record


def migrar_lab(fila: dict, logfile: Path):
    if fila.get("empresa_lab_version") == empresa_lab.VERSION: return
    if fila.get("produto") != "SUSPENSO": raise RuntimeError("produto deve permanecer suspenso")
    for task in fila["tarefas"]:
        if task["id"] in {"EV-001", "EV-002", "EV-003"}: continue
        if task["id"] in {"EV-006", "EV-008", "EV-009", "EV-010", "EV-011", "EV-012", "EV-014", "EV-015", "EV-016", "EV-017", "EV-020"}:
            task["escopo_evidencia"] = "REGRESSAO_FIXTURE_NAO_CERTIFICA_REQUISITO"
            continue
        if task.get("acao") == "prova_vertical_lab": continue
        task["estado_pre_lab"] = task.get("estado")
        task["motivo_pre_lab"] = task.get("motivo")
        task.update(estado="BLOQUEADA", motivo="PENDENCIA_INTERNA: gate específico ou integração não implementado nesta revisão", tipo_bloqueio="INTERNO")
        log(logfile,"legacy_claim_downgraded",tarefa=task["id"],estado_anterior=task["estado_pre_lab"])
    previous_version = fila.get("empresa_lab_version")
    known = {task["id"] for task in fila["tarefas"]}
    for tid, (case, profile) in empresa_lab.LAB_TASKS.items():
        if tid not in known:
            fila["tarefas"].append(_task(tid,"prova_vertical_lab",profile,case,limit=1))
        else:
            task = next(t for t in fila["tarefas"] if t["id"] == tid)
            if previous_version == "lab-v2" and task.get("estado") == "CONCLUIDA" and task.get("ultima_evidencia", {}).get("lab_evidence"):
                task["escopo_evidencia"] = "LAB_V2_HISTORICO_REVALIDAR_ARTEFATO"
                continue
            task.setdefault("historico_requalificacao", []).append({"version":fila.get("empresa_lab_version"),"estado":task.get("estado"),"motivo":task.get("motivo"),"ultima_evidencia":task.get("ultima_evidencia")})
            task.update(estado="PENDENTE", tentativas=0, limite_tentativas=1, criterio=case)
            task.pop("motivo",None); task.pop("tipo_bloqueio",None); task.pop("ultima_evidencia",None)
            log(logfile,"lab_requeued_new_version",tarefa=tid,version=empresa_lab.VERSION)
    if "EV-009" in known and empresa_lab.TEAM_TASK_ID not in known:
        pilot = _task(empresa_lab.TEAM_TASK_ID,"prova_colaboracao_lab","A02/B02/G02","handoff analista -> implementação -> revisão independente",limit=1)
        idx = next((i for i, task in enumerate(fila["tarefas"]) if task.get("criterio", "").startswith("screen_")), len(fila["tarefas"]))
        fila["tarefas"].insert(idx, pilot)
        log(logfile,"team_pilot_enqueued",tarefa=pilot["id"])
    fila["empresa_lab_version"] = empresa_lab.VERSION


def recuperar_falhas(fila: dict, logfile: Path):
    migrar_lab(fila, logfile)
    for task in fila["tarefas"]:
        if task.get("estado") == "EM_EXECUCAO" and task.get("worker_pid") != os.getpid():
            task.update(estado="PENDENTE", recuperada_de_execucao_interrompida=True)
            log(logfile,"task_recovered_after_restart",tarefa=task["id"])


def processar_uma(paths, fila_path: Path, logfile: Path, repo: Path) -> bool:
    fila = ler(fila_path, {}); recuperar_falhas(fila, logfile); tasks = fila["tarefas"]
    current = next((task for task in tasks if task.get("estado") == "PENDENTE"), None)
    if not current:
        gravar(fila_path, fila); return False
    current.update(estado="EM_EXECUCAO", iniciado_em=time.time(), worker_pid=os.getpid(), tentativas=int(current.get("tentativas", 0)) + 1)
    gravar(fila_path, fila); log(logfile, "task_started", tarefa=current["id"], acao=current["acao"], tentativa=current["tentativas"])
    alive = threading.Event(); alive.set()
    def pulse():
        while alive.is_set():
            time.sleep(2.0)
            if alive.is_set():
                gravar(arquivos(paths)[2], {"pid": os.getpid(), "em": time.time(), "atual": current["id"], "pendentes": sum(t.get("estado") == "PENDENTE" for t in tasks), "concluidas": sum(t.get("estado") == "CONCLUIDA" for t in tasks)})
    thread = threading.Thread(target=pulse, daemon=True); thread.start()
    try:
        result = executar(current, repo, fila)
    except Exception as exc:
        result = _completed("", repr(exc), 1, checks=["executor_exception"])
    finally:
        alive.clear(); thread.join(timeout=3)
    evidence = _evidence(arquivos(paths)[0], current, result)
    current.setdefault("evidencias", []).append(evidence); current["ultima_evidencia"] = evidence
    if result.get("blocked"):
        current["estado"] = "BLOQUEADA"; current["motivo"] = result.get("stdout", "bloqueio não classificado"); current["tipo_bloqueio"] = "INTERNO"
    elif result["ok"]:
        current.pop("motivo", None)
        current["estado"] = "CONCLUIDA"; current["codigo"] = 0; current["saida"] = f"evidência: {evidence['file']}"
    elif current["tentativas"] < int(current.get("limite_tentativas", 2)):
        current["estado"] = "PENDENTE"; current["ultima_falha"] = evidence
        log(logfile, "task_retry_scheduled", tarefa=current["id"], tentativa=current["tentativas"], evidencia=evidence["file"])
    else:
        current["estado"] = "FALHOU"; current["motivo"] = "limite de tentativas atingido; exige investigação"; current["tipo_bloqueio"] = "INTERNO"; current["ultima_falha"] = evidence
        log(logfile, "task_escalated", tarefa=current["id"], evidencia=evidence["file"])
    gravar(fila_path, fila); log(logfile, "task_finished", tarefa=current["id"], estado=current["estado"], evidencia=evidence["file"])
    return True


def reenfileirar(fila: dict, ids: list[str], motivo: str, logfile: Path) -> list[str]:
    """Requalificação após correção (04/12): FALHOU/BLOQUEADA volta a PENDENTE com tentativas zeradas; a falha anterior
    fica em 'historico' (nada é apagado nem reclassificado). Só com o worker PARADO (ele regrava a fila inteira)."""
    feitos = []
    for task in fila["tarefas"]:
        if task["id"] in ids and task.get("estado") in ("FALHOU", "BLOQUEADA"):
            task.setdefault("historico", []).append({k: task.get(k) for k in ("estado", "motivo", "tentativas", "ultima_falha", "ultima_evidencia")})
            task.update(estado="PENDENTE", tentativas=0, requalificacao=motivo)
            task.pop("motivo", None)
            log(logfile, "task_requeued", tarefa=task["id"], motivo=motivo)
            feitos.append(task["id"])
    return feitos


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--root", required=True); parser.add_argument("--repo", required=True); parser.add_argument("--interval", type=float, default=5)
    parser.add_argument("--reenfileirar", help="IDs separados por vírgula (worker parado)"); parser.add_argument("--motivo", default="")
    args = parser.parse_args(); paths = get_paths(args.root).ensure(); root, fila_path, heartbeat, logfile = inicializar(paths); repo = Path(args.repo)
    # AUD-010 (05/12): instância única por fila. Sem isto, um segundo worker devolvia a PENDENTE a tarefa EM_EXECUCAO
    # do primeiro (pid diferente) e os dois a executavam. O SO solta a trava se o processo morrer (AUD-004).
    trava = OperationLock(root / "worker.lock", f"empresa-worker-{os.getpid()}", "empresa_worker", timeout=1.0)
    try:
        trava.acquire()
    except LockTimeout as exc:
        raise SystemExit(f"outro worker já usa esta fila: {exc}")
    if args.reenfileirar:
        if not args.motivo:
            raise SystemExit("--motivo é obrigatório (o que mudou para valer a nova tentativa)")
        fila = ler(fila_path, {}); feitos = reenfileirar(fila, args.reenfileirar.split(","), args.motivo, logfile); gravar(fila_path, fila)
        print("reenfileiradas:", feitos); return
    log(logfile, "worker_started", pid=os.getpid(), schema="v2")
    while True:
        fila = ler(fila_path, {}); recuperar_falhas(fila, logfile); tasks = fila["tarefas"]
        current = next((task for task in tasks if task.get("estado") == "EM_EXECUCAO"), None)
        gravar(heartbeat, {"pid": os.getpid(), "em": time.time(), "atual": current and current["id"], "pendentes": sum(task.get("estado") == "PENDENTE" for task in tasks), "concluidas": sum(task.get("estado") == "CONCLUIDA" for task in tasks)})
        gravar(fila_path, fila)
        processar_uma(paths, fila_path, logfile, repo)
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
