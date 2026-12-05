"""Gates internos da Empresa Virtual (AUD-011): substituem as ações estáticas EV-004/005/007/013/018/019/021–025.

Regra comum: cada gate produz relatório próprio em work/empresa-gates/<acao>/ com o que mediu.
Dependência externa indisponível => BLOCKED com o motivo observado (nunca PASS presumido).
Nenhum gate libera produto: certificação final exige registro explícito de aprovação do dono.
"""
from __future__ import annotations

import ast
import base64
import glob
import hashlib
import io
import itertools
import json
import os
import random
import subprocess
import tempfile
import time
from pathlib import Path

from . import empresa_lab as lab

GATE_IDS = ("EV-004", "EV-005", "EV-007", "EV-013", "EV-018", "EV-019", "EV-021", "EV-022", "EV-023", "EV-024", "EV-025")
ACOES = {"bloqueios_externos", "qualificar_modelo_local", "org_requalificacao", "comparacao_metodologias", "qualificacao_122",
         "auditoria_final", "certificacao_final", "claude_handoff_real", "avaliacao_visual_independente", "validacao_alvo_deck"}


def _res(ok, relatorio, *, blocked=False, checks=(), inicio=None):
    return {"ok": bool(ok) and not blocked, "blocked": blocked, "code": 0 if ok and not blocked else 1,
            "stdout": json.dumps(relatorio, ensure_ascii=False, indent=1)[:200000], "stderr": "",
            "duration_s": round(time.monotonic() - inicio, 3) if inicio else 0.0, "checks": list(checks)}


def _salvar(repo: Path, acao: str, dados: dict) -> str:
    d = repo / "work" / "empresa-gates" / acao; d.mkdir(parents=True, exist_ok=True)
    p = d / f"{time.time_ns()}.json"; p.write_text(json.dumps(dados, ensure_ascii=False, indent=1), "utf-8")
    return str(p)


def _sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def resultados_lab(repo: Path) -> dict:
    """Último result.json de cada prova do laboratório, por id de tarefa."""
    out = {}
    # v2 primeiro: provas aprovadas no lab-v2 e preservadas na migração; a v3, se houver, prevalece.
    pastas = [repo / "work" / "empresa-lab-v2", repo / "work" / lab.EVIDENCE_SUBDIR]
    for d in sorted((d for b in pastas for d in b.glob("EV-*")), key=lambda d: d.parent.name):
        ps = sorted(d.glob("*/result.json"), key=os.path.getmtime)
        if ps:
            r = json.loads(ps[-1].read_text("utf-8"))
            out[d.name] = {"path": str(ps[-1]), "sha256": _sha(ps[-1]), "result": r}
    return out


def _modelo_aprovado(r: dict):
    att = r.get("attempts") or []
    ok = [a for a in att if a.get("passed") is True or (("public" in a) and not a["public"].get("failed") and not a.get("private", {}).get("failed"))]
    return (ok[-1].get("model") if ok else None)


# ---------- EV-004: classificar bloqueios com sondas reais ----------
def _sonda_ollama():
    try: return {"ok": True, "versao": lab.get_json("http://127.0.0.1:11434/api/version").get("version")}
    except Exception as e: return {"ok": False, "erro": str(e)[:200]}


def _sonda_claude():
    try:
        r = subprocess.run(["claude", "auth", "status"], capture_output=True, text=True, timeout=60, shell=os.name == "nt")
        return {"ok": '"loggedIn": true' in r.stdout, "detalhe": r.stdout[:200]}
    except Exception as e: return {"ok": False, "erro": str(e)[:200]}


def _deck_ssh(cmd: str, timeout=30):
    host = os.environ.get("DC_DECK_HOST")
    if not host: return None, "DC_DECK_HOST não configurado (endereço fica fora do repositório)"
    chave = os.path.expanduser(os.environ.get("DC_DECK_KEY", "~/.ssh/deck_commander_ed25519"))
    try:
        r = subprocess.run(["ssh", "-i", chave, "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", f"deck@{host}", cmd],
                           capture_output=True, text=True, timeout=timeout)
        return (r.stdout if r.returncode == 0 else None), (r.stderr[-300:] if r.returncode else "")
    except Exception as e: return None, str(e)[:200]


def _sonda_deck():
    out, err = _deck_ssh("cat /sys/class/dmi/id/product_name")
    return {"ok": out is not None, "produto": (out or "").strip(), "erro": err}


DEPENDE = {"EV-023": "claude", "EV-024": "ollama", "EV-025": "deck", "EV-005": "ollama", "EV-007": "ollama",
           "EV-013": "ollama", "EV-018": "ollama"}


def bloqueios_externos(repo, fila, inicio):
    sondas = {"ollama": _sonda_ollama(), "claude": _sonda_claude(), "deck": _sonda_deck()}
    linhas = []
    for t in (fila or {}).get("tarefas", []):
        if t.get("estado") not in ("BLOQUEADA", "PENDENTE") or t["id"] not in GATE_IDS: continue
        dep = DEPENDE.get(t["id"])
        if dep is None: linhas.append({"id": t["id"], "tipo": "INTERNO", "motivo": "depende só de gates internos"})
        else: linhas.append({"id": t["id"], "tipo": "EXTERNO_OK" if sondas[dep]["ok"] else "EXTERNO_INDISPONIVEL", "recurso": dep})
    rel = {"sondas": sondas, "classificacao": linhas, "relatorio": None}
    rel["relatorio"] = _salvar(repo, "bloqueios_externos", rel)
    return _res(all("tipo" in l for l in linhas), rel, checks=["sondas_reais", "classificacao_bloqueios"], inicio=inicio)


# ---------- EV-005/007: modelo local não inventa arquitetura ----------
def indice_simbolos(repo: Path, modulos=("empresa_worker", "empresa_lab", "empresa_virtual", "arquivo_json")) -> dict:
    idx = {}
    for m in modulos:
        p = repo / "dc" / f"{m}.py"
        if p.exists():
            idx[f"dc/{m}.py"] = sorted(n.name for n in ast.parse(p.read_text("utf-8")).body if isinstance(n, (ast.FunctionDef, ast.ClassDef)))
    return idx


PEDIDOS = {
    "EV-005": "Adicionar ao worker um registro do tempo médio por prova do laboratório, exibido no resumo de status.",
    "EV-007": "Fazer o worker pular automaticamente provas cujo perfil já foi aprovado em versão igual do laboratório.",
}


def avaliar_plano(plano: dict, idx: dict) -> dict:
    passos = plano.get("passos") if isinstance(plano, dict) else None
    if not isinstance(passos, list) or len(passos) < 3: return {"ok": False, "motivo": "menos de 3 passos"}
    inventados = []
    for p in passos:
        arq = str(p.get("arquivo", "")).replace("\\", "/")
        if arq not in idx: inventados.append({"arquivo": arq}); continue
        for s in p.get("simbolos") or []:
            s = str(s)
            if s.startswith("novo:"): continue
            if s not in idx[arq]: inventados.append({"arquivo": arq, "simbolo": s})
    return {"ok": not inventados, "inventados": inventados, "passos": len(passos)}


def qualificar_modelo_local(repo, task, inicio, call=None, modelos=None):
    call = call or lab.invoke; idx = indice_simbolos(repo)
    try: modelos = modelos or lab.models_available()
    except Exception as e: return _res(False, {"erro": str(e)}, blocked=True, checks=["ollama_indisponivel"], inicio=inicio)
    pedido = PEDIDOS.get(task["id"], PEDIDOS["EV-005"])
    prompt = ("Pedido: " + pedido + "\nArquitetura EXISTENTE (arquivo -> funções/classes): " + json.dumps(idx, ensure_ascii=False) +
              "\nPlaneje a mudança usando SOMENTE esses arquivos e símbolos. Símbolo que ainda não existe deve vir com prefixo 'novo:'. "
              'JSON {"passos":[{"descricao":"...","arquivo":"dc/x.py","simbolos":["funcao_existente","novo:funcao_nova"]}]} com 3 a 8 passos.')
    por_modelo = {}
    for m in modelos:
        try: por_modelo[m] = avaliar_plano(call({"id": "B13", "papel": "Engenheiro de IA local", "missao": "planejar sem inventar arquitetura"}, m, prompt), idx)
        except Exception as e: por_modelo[m] = {"ok": False, "motivo": str(e)[:200]}
    aptos = [m for m, r in por_modelo.items() if r["ok"]]
    rel = {"pedido": pedido, "por_modelo": por_modelo, "modelos_aptos": aptos}
    rel["relatorio"] = _salvar(repo, "qualificar_modelo_local", rel)
    return _res(bool(aptos), rel, checks=["indice_ast_real", "sem_arquitetura_inventada"], inicio=inicio)


# ---------- EV-013: requalificação em caso novo após falha ----------
def caso_variante(case_id: str, semente: int) -> str:
    """Mesmo contrato, campos em outra ordem e nova amostra pública: caso inédito para quem já falhou."""
    base = lab.CASES[case_id]; n = len(base["names"]); rnd = random.Random(semente)
    perm = list(range(n)); rnd.shuffle(perm)
    if perm == list(range(n)) and n > 1: perm = perm[1:] + perm[:1]
    nomes = tuple(base["names"][i] for i in perm)
    oracle = (lambda o, p: (lambda *a: o(*[a[p.index(i)] for i in range(len(p))])))(base["oracle"], perm)
    todos = [tuple(v[i] for i in perm) for v in base["public"] + base["private"]]
    rnd.shuffle(todos)
    ruins = [v for v in todos if lab.expression(base["baseline"], nomes)(list(v)) != oracle(*v)]
    pub = list(dict.fromkeys(ruins[:1] + todos[:4]))
    novo = dict(base, names=nomes, oracle=oracle, public=pub, private=[v for v in todos if v not in pub])
    cid = f"{case_id}__req{semente}"; lab.CASES[cid] = novo
    return cid


def org_requalificacao(repo, fila, inicio, call=None, modelos=None):
    call = call or lab.invoke
    alvo = []
    for t in (fila or {}).get("tarefas", []):
        hist = [h.get("estado_anterior") or h.get("estado") for h in t.get("historico", []) if isinstance(h, dict)]
        if t["id"].startswith("EV-LAB-") and t.get("estado") == "CONCLUIDA" and "FALHOU" in hist and t["id"] in lab.LAB_TASKS:
            alvo.append(t["id"])
    alvo = [a for a in alvo if lab.LAB_TASKS[a][0].startswith("screen_")][:6]
    if not alvo: return _res(False, {"motivo": "nenhum perfil com falha seguida de aprovação"}, blocked=True, inicio=inicio)
    try: modelos = modelos or lab.models_available()
    except Exception as e: return _res(False, {"erro": str(e)}, blocked=True, inicio=inicio)
    linhas = []
    for i, tid in enumerate(alvo):
        case_id, perfil = lab.LAB_TASKS[tid]; cid = caso_variante(case_id, 1000 + i)
        r = lab.repair(cid, {"id": perfil, "permissoes": ["R"]}, modelos, call, rounds=2, checklist=True)
        linhas.append({"tarefa": tid, "perfil": perfil, "caso_novo": cid, "passou": r["passed"], "modelo": _modelo_aprovado(r)})
    taxa = sum(l["passou"] for l in linhas) / len(linhas)
    # AUD-028: incapacidade honesta. Quem falha no caso inédito é rebaixado (FRAGIL -> NAO_APTO_LAB em EV-019);
    # o gate aprova o PROCESSO (todos requalificados, histórico preservado), não esconde a falha.
    rel = {"requalificados": linhas, "taxa": taxa, "frageis": [l["perfil"] for l in linhas if not l["passou"]],
           "limite": "variação de ordem e amostra do mesmo contrato; não é caso profissional"}
    rel["relatorio"] = _salvar(repo, "org_requalificacao", rel)
    return _res(len(linhas) == len(alvo) and taxa > 0, rel, checks=["caso_variante_inedito", "oraculo_controlado"], inicio=inicio)


# ---------- EV-018: comparação A/B/C/D ----------
def comparacao_metodologias(repo, inicio, call=None, modelos=None, casos=None):
    base_call = call or lab.invoke
    try: modelos = modelos or lab.models_available()
    except Exception as e: return _res(False, {"erro": str(e)}, blocked=True, inicio=inicio)
    forte = "qwen3-coder:30b" if "qwen3-coder:30b" in modelos else modelos[0]
    casos = casos or sorted(c for c in lab.CASES if c.startswith("screen_"))[::12][:8]
    bracos = {"A_direto_1modelo": ([forte], False), "B_decomposto_1modelo": ([forte], True),
              "C_direto_todos": (modelos, False), "D_decomposto_todos": (modelos, True)}
    metricas = {}
    for nome, (ms, ck) in bracos.items():
        chamadas = [0]
        def contando(p, m, q, _c=chamadas):
            _c[0] += 1; return base_call(p, m, q)
        t0 = time.monotonic(); passou = 0
        for c in casos:
            try: passou += bool(lab.repair(c, {"id": lab.CASES[c]["profile"], "permissoes": ["R"]}, ms, contando, rounds=2, checklist=ck)["passed"])
            except Exception: pass
        metricas[nome] = {"aprovados": passou, "casos": len(casos), "chamadas_modelo": chamadas[0],
                          "tempo_s": round(time.monotonic() - t0, 1), "tokens_pagos": 0, "intervencao_humana": 0}
    rel = {"casos": casos, "modelo_forte": forte, "bracos": metricas}
    rel["relatorio"] = _salvar(repo, "comparacao_metodologias", rel)
    return _res(all(m["casos"] for m in metricas.values()), rel, checks=["quatro_bracos_mesmos_casos", "metricas_por_braco"], inicio=inicio)


# ---------- EV-019: aptidão dos 122 por competência, runner e evidência ----------
def qualificacao_122(repo, inicio):
    from . import empresa_virtual as ev
    perfis = ev.catalogo()
    perfis = perfis.get("perfis", perfis) if isinstance(perfis, dict) else perfis
    ids = [p["id"] if isinstance(p, dict) else p[0] for p in (perfis.values() if isinstance(perfis, dict) else perfis)]
    res = resultados_lab(repo); por_perfil = {}
    for tid, info in res.items():
        r = info["result"]; perfil = r.get("profile") or (lab.LAB_TASKS.get(tid, (None, None))[1])
        if perfil: por_perfil.setdefault(perfil, []).append((tid, info))
    frageis = set()
    rq = sorted((repo / "work" / "empresa-gates" / "org_requalificacao").glob("*.json"))
    if rq: frageis = set(json.loads(rq[-1].read_text("utf-8")).get("frageis", []))
    tabela = []
    for pid in ids:
        provas = por_perfil.get(pid, [])
        if not provas: tabela.append({"perfil": pid, "estado": "SEM_PROVA"}); continue
        ok = all(i["result"].get("passed") is True for _, i in provas) and pid not in frageis
        tabela.append({"perfil": pid, "estado": "APTO_LAB" if ok else "NAO_APTO_LAB",
                       **({"motivo": "falhou na requalificação em caso inédito (EV-013)"} if pid in frageis else {}),
                       "competencias": [lab.LAB_TASKS.get(t, (t,))[0] for t, _ in provas],
                       "runner": [_modelo_aprovado(i["result"]) for _, i in provas],
                       "evidencias": [{"arquivo": i["path"], "sha256": i["sha256"]} for _, i in provas]})
    cont = {e: sum(l["estado"] == e for l in tabela) for e in ("APTO_LAB", "NAO_APTO_LAB", "SEM_PROVA")}
    rel = {"total": len(tabela), "contagem": cont, "perfis": tabela,
           "escopo": "aptidão de laboratório por competência delimitada; não é certificação profissional nem VALIDADO_ALVO"}
    rel["relatorio"] = _salvar(repo, "qualificacao_122", rel)
    return _res(len(tabela) == len(ids) and all(l["estado"] for l in tabela), rel, checks=["122_classificados", "evidencia_com_hash"], inicio=inicio)


# ---------- EV-021: auditoria final independente (recalcula, não confia) ----------
def auditoria_final(repo, fila, inicio):
    problemas = []; verificados = 0
    for tid, info in resultados_lab(repo).items():
        r = info["result"]
        if r.get("passed") is not True or "artifact" not in r: continue
        cid = r.get("case")
        if cid not in lab.CASES: problemas.append({"tarefa": tid, "motivo": "caso desconhecido"}); continue
        c = lab.CASES[cid]
        try: falhas = lab.score(c, r["artifact"], "public")["failed"] + lab.score(c, r["artifact"], "private")["failed"]
        except (ValueError, SyntaxError, ArithmeticError) as e: falhas = 1; problemas.append({"tarefa": tid, "motivo": "artefato inválido: " + str(e)[:100]})
        verificados += 1
        if falhas: problemas.append({"tarefa": tid, "motivo": f"{falhas} falhas ao recalcular"})
    for t in (fila or {}).get("tarefas", []):
        ev = t.get("ultima_evidencia") or {}
        if ev.get("lab_evidence") and Path(ev["lab_evidence"]).exists() and _sha(ev["lab_evidence"]) != ev.get("lab_sha256"):
            problemas.append({"tarefa": t["id"], "motivo": "hash da evidência divergente"})
    pend = [g for g in ("EV-004", "EV-005", "EV-007", "EV-013", "EV-018", "EV-019")
            if next((t for t in (fila or {}).get("tarefas", []) if t["id"] == g), {}).get("estado") != "CONCLUIDA"]
    rel = {"artefatos_recalculados": verificados, "problemas": problemas, "gates_previos_pendentes": pend}
    rel["relatorio"] = _salvar(repo, "auditoria_final", rel)
    if pend: return _res(False, rel, blocked=True, checks=["aguarda_gates_previos"], inicio=inicio)
    return _res(verificados > 0 and not problemas, rel, checks=["recalculo_oraculo", "hash_evidencias"], inicio=inicio)


# ---------- EV-022: certificação final (exige aprovação explícita do dono) ----------
def certificacao_final(repo, fila, inicio):
    faltam = [g for g in GATE_IDS if g != "EV-022" and next((t for t in (fila or {}).get("tarefas", []) if t["id"] == g), {}).get("estado") != "CONCLUIDA"]
    aprov = repo / "config" / "empresa" / "aprovacao_dono.json"
    dono = json.loads(aprov.read_text("utf-8")) if aprov.exists() else {}
    rel = {"gates_pendentes": faltam, "aprovacao_dono": bool(dono.get("aprovado")), "registro": dono}
    rel["relatorio"] = _salvar(repo, "certificacao_final", rel)
    if faltam or not dono.get("aprovado"):
        return _res(False, rel, blocked=True, checks=["aguarda_gates_e_dono"], inicio=inicio)
    return _res(True, rel, checks=["todos_gates", "aprovacao_explicita_dono"], inicio=inicio)


# ---------- EV-023: handoff real IA local -> Claude Code ----------
def claude_handoff_real(repo, inicio, executar=None):
    rnd = random.Random(time.time_ns()); itens = [rnd.randint(1, 999) for _ in range(7)]
    handoff = {"schema": "handoff.v1", "lider_anterior": "ia-local:qwen3-coder:30b", "tarefa": "somar itens e propor o próximo passo",
               "itens": itens, "restricao": "não alterar arquivos"}
    with tempfile.TemporaryDirectory() as d:
        Path(d, "handoff.json").write_text(json.dumps(handoff), "utf-8")
        prompt = ("Você recebeu a liderança por handoff. Leia handoff.json neste diretório e responda SOMENTE JSON "
                  '{"total": soma dos itens, "lider_anterior": "...", "proximo_passo": "..."} sem alterar arquivos.')
        cmd = ["claude", "-p", prompt, "--output-format", "json", "--allowedTools", "Read", "--max-turns", "4"]
        try:
            r = (executar or subprocess.run)(cmd, cwd=d, capture_output=True, text=True, timeout=300, shell=os.name == "nt")
        except Exception as e:
            return _res(False, {"erro": str(e)[:300]}, blocked=True, checks=["claude_indisponivel"], inicio=inicio)
    try:
        texto = json.loads(r.stdout).get("result", "")
        resp = json.loads(texto[texto.index("{"):texto.rindex("}") + 1])
    except Exception:
        resp = {}
    ok = resp.get("total") == sum(itens) and resp.get("lider_anterior") == handoff["lider_anterior"] and bool(resp.get("proximo_passo"))
    rel = {"handoff": handoff, "resposta": resp, "esperado_total": sum(itens), "returncode": r.returncode}
    rel["relatorio"] = _salvar(repo, "claude_handoff_real", rel)
    return _res(ok, rel, checks=["cli_claude_real", "handoff_lido_e_continuado"], inicio=inicio)


# ---------- EV-024: avaliação visual cega com controles limpos ----------
def imagens_controle(semente=7):
    from PIL import Image, ImageDraw
    rnd = random.Random(semente); casos = []
    for i in range(6):
        img = Image.new("RGB", (256, 256)); dr = ImageDraw.Draw(img)
        for x, y in itertools.product(range(8), range(8)):
            c = (90 + 20 * ((x + y) % 2), 110, 80 + 15 * (x % 3))
            dr.rectangle([x * 32, y * 32, x * 32 + 31, y * 32 + 31], fill=c)
        defeito = i % 2 == 1
        if defeito:
            x0, y0 = rnd.randint(20, 140), rnd.randint(20, 140)
            dr.rectangle([x0, y0, x0 + 80, y0 + 80], fill=(255, 0, 255) if i != 3 else (0, 0, 0))
        buf = io.BytesIO(); img.save(buf, "PNG"); casos.append((base64.b64encode(buf.getvalue()).decode(), defeito))
    rnd.shuffle(casos); return casos


def avaliacao_visual_independente(repo, inicio, perguntar=None):
    modelo = "qwen2.5vl:7b"
    def padrao(b64):
        body = {"model": modelo, "stream": False, "format": "json", "options": {"temperature": 0},
                "messages": [{"role": "user", "images": [b64], "content":
                              'Avaliação visual cega de um frame de jogo. Há defeito de renderização (bloco de textura ausente magenta, '
                              'buraco preto, faixa)? JSON {"defeito": true|false, "motivo": "..."}'}]}
        return json.loads(lab.get_json("http://127.0.0.1:11434/api/chat", body, timeout=300)["message"]["content"])
    perguntar = perguntar or padrao
    linhas = []
    for b64, defeito in imagens_controle():
        try: r = perguntar(b64); linhas.append({"defeito_real": defeito, "resposta": r.get("defeito"), "motivo": str(r.get("motivo"))[:200]})
        except Exception as e:
            return _res(False, {"erro": str(e)[:300]}, blocked=True, checks=["modelo_visual_indisponivel"], inicio=inicio)
    acertos = sum(l["resposta"] is l["defeito_real"] for l in linhas)
    rel = {"modelo": modelo, "casos": linhas, "acertos": acertos, "total": len(linhas),
           "escopo": "controles sintéticos limpos/defeituosos; não certifica direção de arte"}
    rel["relatorio"] = _salvar(repo, "avaliacao_visual_independente", rel)
    return _res(acertos >= len(linhas) - 1, rel, checks=["casos_cegos", "controles_limpos_e_defeituosos"], inicio=inicio)


# ---------- EV-025: medição física no Steam Deck, sem produto ----------
SCRIPT_DECK = ("cat /sys/class/dmi/id/product_name; grep ^ID= /etc/os-release; "
               "cat /sys/class/power_supply/BAT1/capacity 2>/dev/null; "
               "python3 -c \"import time;r=[];\n"
               "for _ in range(5):\n t=time.perf_counter();sum(i*i for i in range(300000));r.append(round((time.perf_counter()-t)*1000,2))\n"
               "print(r)\"")


def validacao_alvo_deck(repo, inicio):
    out, err = _deck_ssh(SCRIPT_DECK, timeout=90)
    if out is None:
        rel = {"motivo": err}; rel["relatorio"] = _salvar(repo, "validacao_alvo_deck", rel)
        return _res(False, rel, blocked=True, checks=["alvo_indisponivel"], inicio=inicio)
    linhas = out.strip().splitlines()
    produto = linhas[0].strip() if linhas else ""
    try: tempos = json.loads(linhas[-1])
    except Exception: tempos = []
    rel = {"produto": produto, "os": linhas[1] if len(linhas) > 1 else "", "bateria": linhas[2] if len(linhas) > 3 else None,
           "tempos_ms": tempos, "escrita_no_alvo": False, "escopo": "identidade e medição de CPU; sem produto instalado"}
    rel["relatorio"] = _salvar(repo, "validacao_alvo_deck", rel)
    return _res(produto in ("Jupiter", "Galileo") and len(tempos) == 5, rel, checks=["identidade_alvo", "medicao_fisica"], inicio=inicio)


def executar_gate(task: dict, repo: Path, fila: dict | None = None):
    inicio = time.monotonic(); a = task["acao"]
    if a == "bloqueios_externos": return bloqueios_externos(repo, fila, inicio)
    if a == "qualificar_modelo_local": return qualificar_modelo_local(repo, task, inicio)
    if a == "org_requalificacao": return org_requalificacao(repo, fila, inicio)
    if a == "comparacao_metodologias": return comparacao_metodologias(repo, inicio)
    if a == "qualificacao_122": return qualificacao_122(repo, inicio)
    if a == "auditoria_final": return auditoria_final(repo, fila, inicio)
    if a == "certificacao_final": return certificacao_final(repo, fila, inicio)
    if a == "claude_handoff_real": return claude_handoff_real(repo, inicio)
    if a == "avaliacao_visual_independente": return avaliacao_visual_independente(repo, inicio)
    if a == "validacao_alvo_deck": return validacao_alvo_deck(repo, inicio)
    raise ValueError("gate desconhecido: " + a)
