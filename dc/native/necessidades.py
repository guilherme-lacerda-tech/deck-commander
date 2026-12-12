"""Planejamento dinâmico: quando os objetivos escritos acabam, gera objetivos a partir de necessidades REAIS.

Fontes (em ordem de prioridade; nada é inventado para ocupar worker):
  1. regressao   teste que falhou na integração contínua (<base>/ci/ultima_suite.json, gravado por dc.native.ci)
                 -> objetivo de reparo cujo oráculo é o próprio teste existente, embutido (determinístico, sem IA)
  2. integracao  módulo aprovado pelas IAs que nenhum componente do produto usa (sem consumidor)
                 -> uma IA (diferente da implementadora) propõe consumidor + âncoras; o objetivo só entra se:
                    consumidor existe na área do Claude (coordenacao/areas.json), tem ≤ 400 linhas, as âncoras
                    compilam e FALHAM hoje no sandbox, e os testes atuais do consumidor viram critérios de regressão.
Saída: specs/objetivos_dinamicos.json (o planejador aberto lê junto com objetivos_produto.json).
Cada necessidade tem no máximo 3 propostas; depois fica 'necessidade_bloqueada' (registrada, não repetida).
"""
from __future__ import annotations

import ast
import json
import re
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]  # padrão; em uso vale planejador_aberto.REPO (testes trocam)


def _repo() -> Path:
    from dc.native import planejador_aberto
    return planejador_aberto.REPO
AREAS_PADRAO = {"codex": ["dc/ps4/", "dc/ps3/", "dc/ps3_", "dc/ps4_", "dc/native_engine", "native/", "tools/native/"]}
MAX_PROPOSTAS = 3
INTERVALO_S = 600
LINHAS_CONSUMIDOR = 400


def _areas(base: Path) -> dict:
    try:
        return json.loads((base / "coordenacao" / "areas.json").read_text("utf-8"))
    except (OSError, ValueError):
        return AREAS_PADRAO


def area_codex(base: Path, caminho: str) -> bool:
    c = caminho.replace("\\", "/")
    return any(c.startswith(p) for p in _areas(base).get("codex", []))


def _dotted(mod: str) -> str:
    return mod[:-3].replace("/", ".")


def _usa(texto: str, mod: str) -> bool:
    d = _dotted(mod)
    pac, nome = d.rsplit(".", 1)
    return bool(re.search(rf"import {re.escape(d)}\b|from {re.escape(d)} import|from {re.escape(pac)} import [^\n]*\b{nome}\b"
                          rf"|_ia\(['\"]{nome}['\"]\)|carregar\(['\"]{re.escape(d)}['\"]\)", texto))


def orfaos(repo: Path, objetivos: list[dict]) -> list[str]:
    prod = {p.relative_to(repo).as_posix(): p.read_text("utf-8", "replace") for p in (repo / "dc").rglob("*.py")}
    out = []
    for m in sorted({o["modulo"] for o in objetivos}):
        if m in prod and not any(_usa(t, m) for k, t in prod.items() if k != m):
            out.append(m)
    return out


def _ext_wrapper(src: str, nome: str, func: str) -> str:
    return (f"import inspect, pathlib, tempfile\n_src = {src!r}\n_ns = {{}}\n"
            f"exec(compile(_src, '<teste existente {nome}>', 'exec'), _ns)\n_f = _ns[{func!r}]\n"
            "_f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})")


def _testes_simples(src: str) -> list[str]:
    try:
        arv = ast.parse(src)
    except SyntaxError:
        return []
    return [n.name for n in arv.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")
            and all(a.arg == "tmp_path" for a in n.args.args) and not n.decorator_list]


def _modulo_do_teste(src: str) -> tuple[str, str] | None:
    try:
        arv = ast.parse(src)
    except SyntaxError:
        return None
    for n in arv.body:
        if isinstance(n, ast.ImportFrom) and (n.module or "").startswith("dc.") and n.names:
            return n.module.replace(".", "/") + ".py", n.names[0].name
        if isinstance(n, ast.ImportFrom) and n.module == "dc" and n.names:
            return f"dc/{n.names[0].name}.py", None
    return None


def coletar(base: Path, repo: Path, objetivos: list[dict]) -> list[dict]:
    nec = []
    try:
        ci = json.loads((base / "ci" / "ultima_suite.json").read_text("utf-8"))
    except (OSError, ValueError):
        ci = {}
    por_arq: dict[str, list[str]] = {}
    for f in ci.get("falhas", []):
        arq, _, teste = f.partition("::")
        por_arq.setdefault(arq, []).append(teste.split("[")[0])
    for arq, testes in por_arq.items():
        if Path(arq).name.startswith("test_plan_"):
            continue  # oráculo de plano em andamento, não regressão
        nec.append({"tipo": "regressao", "id": "REP-" + re.sub(r"[^A-Z0-9]+", "-", Path(arq).stem[5:].upper()),
                    "arquivo": arq, "testes": sorted(set(testes)), "commit": ci.get("commit")})
    try:  # QA físico do Deck (jornadas reais) trazido pela ponte status_deck: falha vira necessidade de correção
        qa = json.loads((base / "ci" / "qa_jornadas.json").read_text("utf-8"))
    except (OSError, ValueError):
        qa = {}
    for r in qa.get("jornadas", []):
        if not r.get("ok") and r.get("modulos"):
            nec.append({"tipo": "qa", "id": "QA-" + re.sub(r"[^A-Z0-9]+", "-", _sem_acento(r["jornada"]).upper()).strip("-")[:40],
                        "jornada": r["jornada"], "perfil": r.get("perfil"), "erro": _sanear(r.get("erro") or ""),
                        "modulos": [m for m in r["modulos"] if (repo / m).is_file()], "em": qa.get("em")})
    for m in orfaos(repo, objetivos):
        if not area_codex(base, m):
            nec.append({"tipo": "integracao", "id": "INT-" + re.sub(r"[^A-Z0-9]+", "-", _dotted(m)[3:].upper()), "modulo": m})
    return nec


def _sem_acento(t: str) -> str:
    import unicodedata
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()


def _sanear(t: str) -> str:
    """Evidência do Deck que vai para IAs: sem IPs, caminhos de usuário, tokens ou e-mails."""
    t = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", "<ip>", t)
    t = re.sub(r"(/home/|C:\\Users\\)[^\s'\"]+", "<caminho>", t)
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "<email>", t)
    t = re.sub(r"\b[A-Za-z0-9_-]{32,}\b", "<token>", t)
    return t[:600]


def prompt_qa(repo: Path, n: dict) -> str:
    mods = "\n\n".join(f"### {m}\nAPI pública:\n{_api((repo / m).read_text('utf-8', 'replace'))}" for m in n["modulos"])
    return (
        "Você é o ENGENHEIRO DE CORREÇÃO do Deck Commander (Python). O agente autorizado do Steam Deck executou uma jornada"
        f" REAL de usuário e ela falhou.\nPerfil: {n.get('perfil')}\nJornada: {n['jornada']}\nEvidência (sanitizada): {n['erro']}\n\n"
        f"Módulos que a jornada exercita:\n{mods}\n\n"
        "Escolha o módulo e a função pública onde está o defeito e escreva testes OFFLINE que REPRODUZEM a falha"
        " (devem falhar hoje e passar após a correção). Responda SOMENTE um JSON:\n"
        '{"modulo": "dc/....py", "funcao": "função pública", "descricao": "defeito e correção esperada",'
        ' "criterios": ["..."], "ancoras": ["corpo python de teste; a função já estará importada; sem rede;'
        ' use tmp_path = __import__(\'pathlib\').Path(__import__(\'tempfile\').mkdtemp()) se precisar"]}\n'
        "Regras: 1 a 3 critérios; nada de rede, subprocess ou caminhos pessoais. Se a falha for de infraestrutura"
        ' (rede fora, Deck ocupado) e não de código, responda {"sem_defeito": "motivo"}.'
    )


def validar_qa(base: Path, repo: Path, n: dict, prop: dict, oraculo) -> dict:
    if not isinstance(prop, dict) or prop.get("sem_defeito"):
        raise ValueError(f"sem defeito de código: {prop.get('sem_defeito') if isinstance(prop, dict) else prop}")
    mod = str(prop.get("modulo", ""))
    if mod not in n["modulos"]:
        raise ValueError(f"módulo fora da jornada: {mod}")
    func = str(prop.get("funcao", ""))
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", func):
        raise ValueError("função inválida")
    crit, anc = list(prop.get("criterios") or []), list(prop.get("ancoras") or [])
    if not (1 <= len(crit) <= 3) or len(anc) != len(crit):
        raise ValueError("critérios e âncoras: 1 a 3, mesma quantidade")
    for a in anc:
        compile(a, "<ancora>", "exec")
        if re.search(r"subprocess|socket|urllib|requests|C:\\\\|/home/", a):
            raise ValueError("âncora usa rede/processo/caminho pessoal")
    regress = []
    for t in sorted((repo / "tests").glob("test_*.py")):
        if t.name.startswith(("test_plan_", "test_necessidade_", "test_deleg_")):
            continue
        s = t.read_text("utf-8", "replace")
        if _usa(s, mod):
            regress += [(t, f) for f in _testes_simples(s)][:4]
    obj = {"id": n["id"], "plataforma": "outros", "marco": 18, "modulo": mod, "funcao": func, "contexto": [],
           "origem": {"tipo": "qa", "jornada": n["jornada"], "perfil": n.get("perfil")}, "consumidor": mod,
           "frente": "dc-produto",
           "descricao": f"Falha real de QA no Deck («{n['jornada']}»): {prop.get('descricao', '')}".strip(),
           "criterios": [f"regressão: {t.name}::{f} continua passando" for t, f in regress[:6]] + crit,
           "ancoras": [_ext_wrapper(t.read_text('utf-8'), f"tests/{t.name}", f) for t, f in regress[:6]] + anc,
           "sem_import": list(range(1, len(regress[:6]) + 1))}
    from dc.native.planejador_aberto import ancoras as gerar_ancoras
    teste_rel = f"tests/test_necessidade_{re.sub(r'[^a-z0-9]+', '_', n['id'].lower())}.py"
    destino = repo / teste_rel
    destino.write_text("import pytest  # noqa: F401\n" + gerar_ancoras(obj, len(obj["ancoras"])), "utf-8")
    try:
        r = oraculo(repo, teste_rel, 300)
    finally:
        destino.unlink(missing_ok=True)
    if r.returncode == 0:
        raise ValueError("âncoras já passam: não reproduzem a falha do Deck")
    saida = (r.stdout or "") + (r.stderr or "")
    falhas = set(re.findall(r"test_ancora_c(\d+)", saida.split("short test summary")[-1]))
    if any(int(j) <= len(regress[:6]) for j in falhas):
        raise ValueError("regressão do módulo já falha hoje no sandbox")
    if "SyntaxError" in saida:
        raise ValueError("âncora com erro de sintaxe")
    return obj


def objetivo_regressao(repo: Path, n: dict) -> dict | None:
    p = repo / n["arquivo"]
    try:
        src = p.read_text("utf-8")
    except OSError:
        return None
    alvo = _modulo_do_teste(src)
    simples = [t for t in _testes_simples(src) if t in n["testes"]]
    if not alvo or not simples:
        return None
    mod, func = alvo
    if func is None:
        nomes = re.findall(r"\bm\.([a-z_]\w*)\(", src)
        func = nomes[0] if nomes else None
    if not func:
        return None
    return {"id": n["id"], "plataforma": "outros", "marco": 16, "modulo": mod, "funcao": func, "contexto": [],
            "origem": {"tipo": "regressao", "arquivo": n["arquivo"], "commit": n.get("commit")},
            "consumidor": mod,
            "descricao": f"Regressão detectada pela integração contínua: {n['arquivo']} falhou no commit {n.get('commit')}. "
                         f"Corrigir {mod} sem quebrar o resto; o teste existente (embutido nas âncoras) é a especificação.",
            "criterios": [f"{t} volta a passar" for t in simples],
            "ancoras": [_ext_wrapper(src, n["arquivo"], t) for t in simples]}


def _api(src: str) -> str:
    try:
        arv = ast.parse(src)
    except SyntaxError:
        return ""
    out = []
    for n in arv.body:
        if isinstance(n, ast.FunctionDef) and not n.name.startswith("_"):
            out.append(f"def {n.name}({ast.unparse(n.args)})" + (f"  # {ast.get_docstring(n).splitlines()[0]}" if ast.get_docstring(n) else ""))
    return "\n".join(out)


def candidatos_consumidor(base: Path, repo: Path, orfao: str) -> list[tuple[str, str]]:
    out = []
    for p in sorted((repo / "dc").rglob("*.py")):
        rel = p.relative_to(repo).as_posix()
        if rel == orfao or area_codex(base, rel) or "/native/" in rel or p.name.startswith("_"):
            continue
        t = p.read_text("utf-8", "replace")
        if t.count("\n") > LINHAS_CONSUMIDOR:
            continue
        doc = (ast.get_docstring(ast.parse(t)) or "").strip().splitlines() if t.strip() else []
        out.append((rel, doc[0][:120] if doc else ""))
    return out


def prompt_integracao(base: Path, repo: Path, n: dict) -> str:
    src = (repo / n["modulo"]).read_text("utf-8", "replace")
    cands = candidatos_consumidor(base, repo, n["modulo"])
    lista = "\n".join(f"- {c}: {d}" for c, d in cands[:120])
    return (
        "Você é o ARQUITETO de integração do Deck Commander (gerenciador de jogos no Steam Deck, Python).\n"
        f"O módulo {n['modulo']} foi implementado e testado, mas NENHUM componente do produto o usa. API pública:\n"
        f"{_api(src)}\n\nDocstring/início:\n{src[:2500]}\n\n"
        f"Componentes que podem consumi-lo (caminho: descrição):\n{lista}\n\n"
        "Escolha UM consumidor onde o uso traz benefício real ao usuário ou à fábrica de ports. Se nenhum fizer sentido,"
        " responda {\"sem_consumidor\": \"motivo\"}. Senão responda SOMENTE um JSON:\n"
        '{"consumidor": "dc/....py", "funcao": "função pública do consumidor que passará a usar o módulo",'
        ' "descricao": "o que muda para o usuário", "criterios": ["...", "..."],'
        ' "ancoras": ["corpo python de teste por critério; a função já estará importada do consumidor;'
        ' use tmp_path = __import__(\'pathlib\').Path(__import__(\'tempfile\').mkdtemp()) se precisar de arquivos;'
        ' prove o comportamento NOVO com assert (deve falhar hoje e passar após a integração)"]}\n'
        "Regras: 1 a 3 critérios; sem rede, sem caminhos pessoais, sem subprocess; a função do consumidor deve existir"
        " ou ser criada; nada de testar só o módulo órfão diretamente."
    )


def validar_proposta(base: Path, repo: Path, n: dict, prop: dict, oraculo) -> dict:
    if not isinstance(prop, dict) or prop.get("sem_consumidor"):
        raise ValueError(f"sem consumidor: {prop.get('sem_consumidor') if isinstance(prop, dict) else prop}")
    cons = str(prop.get("consumidor", ""))
    if cons not in {c for c, _ in candidatos_consumidor(base, repo, n["modulo"])}:
        raise ValueError(f"consumidor fora da lista permitida: {cons}")
    func = str(prop.get("funcao", ""))
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", func):
        raise ValueError("função inválida")
    crit, anc = list(prop.get("criterios") or []), list(prop.get("ancoras") or [])
    if not (1 <= len(crit) <= 3) or len(anc) != len(crit):
        raise ValueError("critérios e âncoras: 1 a 3, mesma quantidade")
    for a in anc:
        compile(a, "<ancora>", "exec")
        if re.search(r"subprocess|socket|urllib|requests|C:\\\\|/home/", a):
            raise ValueError("âncora usa rede/processo/caminho pessoal")
    cons_src = (repo / cons).read_text("utf-8")
    regress = []
    for t in sorted((repo / "tests").glob("test_*.py")):
        if t.name.startswith("test_plan_"):
            continue
        s = t.read_text("utf-8", "replace")
        if _usa(s, cons):
            regress += [(t, f) for f in _testes_simples(s)][:4]
    obj = {"id": n["id"], "plataforma": "outros", "marco": 16, "modulo": cons, "funcao": func, "contexto": [n["modulo"]],
           "origem": {"tipo": "integracao", "orfao": n["modulo"]}, "consumidor": cons,
           "descricao": f"Integrar {n['modulo']} em {cons}: {prop.get('descricao', '')}".strip(),
           "criterios": [f"regressão: {t.name}::{f} continua passando" for t, f in regress[:6]] + crit,
           "ancoras": [_ext_wrapper(t.read_text('utf-8'), f"tests/{t.name}", f) for t, f in regress[:6]] + anc,
           "sem_import": list(range(1, len(regress[:6]) + 1))}
    # o critério novo precisa falhar hoje (senão não é trabalho) e a regressão precisa passar hoje
    from dc.native.planejador_aberto import ancoras as gerar_ancoras
    teste_rel = f"tests/test_necessidade_{re.sub(r'[^a-z0-9]+', '_', n['id'].lower())}.py"
    destino = repo / teste_rel
    destino.write_text("import pytest  # noqa: F401\n" + gerar_ancoras(obj, len(obj["ancoras"])), "utf-8")
    try:
        r = oraculo(repo, teste_rel, 300)
    finally:
        destino.unlink(missing_ok=True)
    if r.returncode == 0:
        raise ValueError("âncoras já passam: a integração proposta não exige trabalho")
    saida = (r.stdout or "") + (r.stderr or "")
    falhas = set(re.findall(r"test_ancora_c(\d+)", saida.split("short test summary")[-1]))
    if any(int(j) <= len(regress[:6]) for j in falhas):
        raise ValueError("regressão do consumidor já falha hoje no sandbox (âncora não reproduzível)")
    if "SyntaxError" in saida:
        raise ValueError("âncora com erro de sintaxe")
    del cons_src
    return obj


def _eventos(base: Path) -> list[dict]:
    from dc.native.planejador_aberto import _eventos as ev
    return ev(base)


def _registro(base: Path, ev: dict) -> None:
    from dc.native.planejador_aberto import _registro as reg
    reg(base, ev)


def _salvar(obj: dict) -> None:
    DINAMICOS = _repo() / "specs" / "objetivos_dinamicos.json"
    try:
        d = json.loads(DINAMICOS.read_text("utf-8"))
    except (OSError, ValueError):
        d = {"schema": 1, "nota": "gerado por dc.native.necessidades; não editar à mão", "objetivos": []}
    d["objetivos"] = [o for o in d["objetivos"] if o["id"] != obj["id"]] + [obj]
    DINAMICOS.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", "utf-8", newline="\n")


def ciclo(base: Path, slots: dict, *, chamar=None, oraculo=None, agora: float | None = None) -> dict | None:
    """Uma necessidade -> no máximo um objetivo novo. Chamado pelo planejador quando não há critério viável."""
    agora = agora or time.time()
    ev = _eventos(base)
    ult = max((e["ts"] for e in ev if e.get("tipo", "").startswith("necessidade_")), default=0)
    if agora - ult < INTERVALO_S:
        return None
    from dc.native.planejador_aberto import _objetivos, _commit
    objs = _objetivos()["objetivos"]
    ids = {o["id"] for o in objs}
    tentativas: dict[str, int] = {}
    for e in ev:
        if e.get("tipo") in ("necessidade_recusada", "necessidade_bloqueada") and e.get("necessidade"):
            tentativas[e["necessidade"]] = tentativas.get(e["necessidade"], 0) + (99 if e["tipo"] == "necessidade_bloqueada" else 1)
    fila = [n for n in coletar(base, _repo(), objs) if n["id"] not in ids and tentativas.get(n["id"], 0) < MAX_PROPOSTAS]
    if not fila:
        e = {"tipo": "necessidade_nenhuma", "motivo": "sem regressão na CI e sem módulo órfão integrável na área do Claude"}
        if not ev or ev[-1].get("tipo") != "necessidade_nenhuma":
            _registro(base, e)
        return e
    n = fila[0]
    if oraculo is None:
        from dc.native.oraculo_isolado import executar as oraculo
    try:
        if n["tipo"] == "regressao":
            obj = objetivo_regressao(_repo(), n)
            if obj is None:
                raise ValueError("teste da regressão usa fixtures além de tmp_path; precisa de revisão humana/Codex")
        else:
            if chamar is None:
                from dc.native.ia_tarefa import chamar
            texto = None
            for modelo in ("nuvem:auto", "ps4-27b"):  # propositor ≠ implementador (o roteador decide depois)
                if modelo.split(":")[0] not in slots and modelo != "ps4-27b":
                    continue
                try:
                    pr = prompt_qa(_repo(), n) if n["tipo"] == "qa" else prompt_integracao(base, _repo(), n)
                    texto = chamar(modelo, pr, papel="raciocinio", timeout=1800)["texto"]
                    break
                except PermissionError:
                    continue
            if texto is None:
                raise ValueError("nenhum propositor disponível")
            m = re.search(r"\{.*\}", texto, re.S)
            prop = json.loads(m.group(0)) if m else {}
            obj = (validar_qa if n["tipo"] == "qa" else validar_proposta)(base, _repo(), n, prop, oraculo)
    except Exception as e:  # noqa: BLE001
        bloq = tentativas.get(n["id"], 0) + 1 >= MAX_PROPOSTAS
        r = {"tipo": "necessidade_bloqueada" if bloq else "necessidade_recusada", "necessidade": n["id"],
             "fonte": n["tipo"], "motivo": f"{type(e).__name__}: {e}"[:1500]}
        _registro(base, r)
        return r
    _salvar(obj)
    _commit(_repo(), ["specs/objetivos_dinamicos.json"], f"Necessidade {n['tipo']} -> objetivo {obj['id']} (consumidor {obj['consumidor']})")
    r = {"tipo": "necessidade_objetivo", "necessidade": n["id"], "fonte": n["tipo"], "consumidor": obj["consumidor"],
         "criterios": len(obj["criterios"])}
    _registro(base, r)
    return r
