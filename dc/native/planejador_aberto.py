"""Planejador aberto: modelos locais transformam objetivos do produto em tarefas verificáveis.

Fluxo (sem Claude/Codex):
  objetivos_produto.json -> escolhe critério pendente (peso por plataforma)
  -> modelo PLANEJADOR (slot diferente do implementador) escreve spec + teste pytest
  -> validação determinística (AST, imports permitidos, tamanho, duplicata, teste VERMELHO no sandbox)
  -> fila.pedir para o slot IMPLEMENTADOR.

Garantias:
  * o teste é congelado no momento do planejamento; o implementador nunca o altera
    (saída != oráculo, oráculo montado ro no bwrap);
  * no máximo PLANOS_POR_CRITERIO tentativas de planejamento por critério; depois o
    critério fica 'bloqueado' com motivo registrado (não paralisa a plataforma);
  * fila sem trabalho pronto -> planeja; fila com trabalho -> não infla.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
import threading
import time
from pathlib import Path
from types import SimpleNamespace

from dc.native import fila

REPO = Path(__file__).resolve().parents[2]
OBJETIVOS = REPO / "specs" / "objetivos_produto.json"
def _objetivos() -> dict:
    obj = json.loads(OBJETIVOS.read_text(encoding="utf-8"))
    try:  # gerados por dc.native.necessidades (validados), ao lado de objetivos_produto.json
        din = json.loads((OBJETIVOS.parent / "objetivos_dinamicos.json").read_text(encoding="utf-8"))
        ids = {o["id"] for o in obj["objetivos"]}
        obj["objetivos"] += [o for o in din.get("objetivos", []) if o["id"] not in ids]
    except (OSError, ValueError, KeyError):
        pass
    return obj
MODELOS = {"ollama": "ollama:qwen3-coder:30b", "ps4": "ps4-27b", "nuvem": "nuvem:auto"}
PLANOS_POR_CRITERIO = 2
PROJETO = "operacao-autonoma"
IMPORTS_OK = {"pytest", "math", "struct", "json", "re", "io", "itertools", "collections", "dataclasses",
              "typing", "hashlib", "statistics", "base64", "binascii", "zlib", "fractions", "decimal"}
NOMES_PROIBIDOS = {"open", "exec", "eval", "compile", "__import__", "globals", "locals", "breakpoint",
                   "input", "os", "sys", "subprocess", "socket", "shutil", "pathlib", "importlib", "ctypes"}

_trava = threading.Lock()
_thread: threading.Thread | None = None
_ultimo = -1e9
INTERVALO_S = 90  # entre rodadas de planejamento (cada uma é curta se não houver slot livre)


def _etapa(obj_id: str, k: int) -> str:
    return f"PLAN-{obj_id}-C{k}"


def _sem_r(etapa: str) -> str:
    """Mesma chave usada por tools/recuperar_falhas.py e revisao_oraculo.json."""
    return re.sub(r"-r\d+$", "", etapa)


def _estado_dir(base: Path) -> Path:
    d = base / "planejamento"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _registro(base: Path, evento: dict) -> None:
    evento = {"ts": time.time(), **evento}
    with (_estado_dir(base) / "planejamento.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(evento, ensure_ascii=False) + "\n")


def _eventos(base: Path) -> list[dict]:
    p = _estado_dir(base) / "planejamento.jsonl"
    if not p.is_file():
        return []
    out = []
    for linha in p.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(linha))
        except ValueError:
            pass
    return out


def situacao(base: Path, rows: list[dict] | None = None) -> dict:
    """Estado de cada critério, derivado da fila + revisao_oraculo + eventos (sem estado próprio mutável)."""
    obj = _objetivos()
    rows = rows if rows is not None else fila.listar(SimpleNamespace(state=base / "estado"))
    revisao_p = base / "revisao_oraculo.json"
    revisao = json.loads(revisao_p.read_text(encoding="utf-8")) if revisao_p.is_file() else {}
    ev = _eventos(base)
    res = {}
    for o in obj["objetivos"]:
        for k, crit in enumerate(o["criterios"], 1):
            et = _etapa(o["id"], k)
            todas = [t for t in rows if t.get("projeto") == PROJETO and t.get("etapa", "").startswith(et + "-v")]
            mine = [t for t in todas if t["estado"] != fila.CANCELADA]  # cancelada não prende o critério
            planos = sum(1 for e in ev if e.get("etapa") == et and e.get("tipo") == "plano_enfileirado")
            # recusa da guarda de privacidade (prompt não saiu do PC, 0 s, nenhuma inferência) não é recusa do plano
            recusas = sum(1 for e in ev if e.get("etapa") == et and e.get("tipo") == "plano_recusado"
                          and "dado pessoal" not in (e.get("motivo") or ""))
            ja = any(e.get("etapa") == et and e.get("tipo") == "criterio_ja_atendido" for e in ev)
            barrado = any(e.get("etapa") == et and e.get("tipo") == "criterio_bloqueado" for e in ev)
            if ja or any(t["estado"] == fila.CONCLUIDA for t in mine):
                st = "concluido"
            elif any(t["estado"] in (fila.PENDENTE, fila.EM_EXECUCAO) for t in mine):
                st = "em_andamento"
            elif barrado:  # o vigia parou repetição improdutiva
                st = "bloqueado"
            elif mine and not any(_sem_r(t["etapa"]) not in revisao for t in mine if t["estado"] == fila.FALHOU):
                # todas as versões esgotaram as refações (r4 -> revisao)
                st = "bloqueado" if planos >= PLANOS_POR_CRITERIO else "replanejar"
            elif mine:
                st = "aguardando_recuperacao"
            elif recusas >= 3 * PLANOS_POR_CRITERIO:
                st = "bloqueado"
            else:
                st = "pendente"
            res[et] = {"objetivo": o["id"], "plataforma": o["plataforma"], "criterio": crit, "estado": st,
                       "planos": planos, "recusas": recusas, "versoes": len({_sem_r(t['etapa']) for t in todas})}
    return res


def escolher(base: Path, rows: list[dict]) -> tuple[dict, int, str] | None:
    """Critério com maior déficit de peso da plataforma; dentro dela, ordem do arquivo."""
    obj = _objetivos()
    sit = situacao(base, rows)
    pesos = obj["pesos"]
    feitos = {p: 0 for p in pesos}
    for s in sit.values():
        if s["estado"] != "pendente":
            feitos[s["plataforma"]] = feitos.get(s["plataforma"], 0) + 1
    total = sum(feitos.values()) or 1
    candidatos = []
    for o in obj["objetivos"]:
        for k, _ in enumerate(o["criterios"], 1):
            et = _etapa(o["id"], k)
            if sit[et]["estado"] == "concluido":
                continue
            if sit[et]["estado"] in ("pendente", "replanejar"):
                if _de_outro_agente(base, o):
                    break  # o Codex reivindicou esse arquivo: não disputar
                deficit = pesos.get(o["plataforma"], 0) / 100 - feitos.get(o["plataforma"], 0) / total
                candidatos.append((-deficit, o, k, et))
            break  # incrementos em ordem: só o primeiro critério não concluído de cada objetivo
    if not candidatos:
        return None
    candidatos.sort(key=lambda c: c[0])
    _, o, k, et = candidatos[0]
    return o, k, et


def _de_outro_agente(base: Path, o: dict) -> bool:
    try:
        from dc.native import coordenacao
        return bool(coordenacao.conflitos(base, "claude-worker", [o["modulo"]]))
    except Exception:  # noqa: BLE001
        return False


def montar_prompt(o: dict, k: int, codigo_atual: str | None, erro_anterior: str | None) -> str:
    crit = o["criterios"][k - 1]
    anteriores = "\n".join(f"- {c}" for c in o["criterios"][:k - 1]) or "- (nenhum)"
    mod = o["modulo"][:-3].replace("/", ".")
    partes = [
        "Você é o PLANEJADOR de uma equipe de IAs locais. Você NÃO implementa: escreve a especificação e o teste pytest",
        "que outro modelo terá de satisfazer. O teste é o critério de aceitação e será congelado.",
        f"\nOBJETIVO {o['id']} (plataforma {o['plataforma']}, marco {o['marco']}):\n{o['descricao']}",
        f"\nCRITÉRIOS JÁ ATENDIDOS (devem continuar valendo):\n{anteriores}",
        f"\nCRITÉRIO DESTA TAREFA:\n- {crit}",
        f"\nMÓDULO ALVO: {o['modulo']} (importar como `from {mod} import ...`).",
    ]
    if codigo_atual:
        partes.append(f"\nCÓDIGO ATUAL DO MÓDULO:\n```python\n{codigo_atual[-12000:]}\n```")
    if erro_anterior:
        partes.append(f"\nPLANO ANTERIOR RECUSADO OU INVIÁVEL, corrija:\n{erro_anterior[-3000:]}")
    partes.append(
        (f"\nASSERÇÕES-ÂNCORA (verdade obrigatória, serão anexadas ao seu teste; seu teste NÃO pode contradizê-las):\n"
         f"```python\n{ancoras(o, k)}\n```" if o.get("ancoras") else "") +
        "\nREGRAS DO TESTE: só pytest e biblioteca padrão pura (math, struct, json, re, io, itertools, collections,"
        " dataclasses, typing, hashlib, statistics, base64, binascii, zlib); proibido open/os/sys/subprocess/socket/"
        "pathlib/eval/exec; dados de entrada literais no próprio teste; de 2 a 5 funções test_* curtas; valores esperados"
        " calculados à mão e coerentes com a descrição (confira a aritmética); o teste DEVE falhar com o código atual"
        " e passar com uma implementação correta; inclua também verificações dos critérios já atendidos."
        "\n\nSEJA CONCISO (limite de tokens): spec com no máximo 12 linhas; sem comentários no teste."
        "\nRESPONDA EXATAMENTE com dois blocos e nada mais:\n```spec\n<especificação em português, objetiva,"
        " com assinaturas e casos limite>\n```\n```python\n<arquivo de teste completo>\n```")
    return "\n".join(partes)


def extrair(texto: str) -> tuple[str, str]:
    """Tolerante a variações comuns dos modelos locais (```py, ```markdown, spec em texto corrido)."""
    blocos = re.findall(r"```([A-Za-z0-9_+-]*)[ \t]*\n(.*?)```", texto, re.S)
    py = [c for lang, c in blocos if lang.lower() in ("python", "py", "python3") and "def test_" in c]
    if not py:
        py = [c for lang, c in blocos if "def test_" in c and "import" in c]
    if not py:
        raise ValueError("resposta sem bloco de teste python (```python com def test_)")
    teste = py[-1]
    outros = [c for lang, c in blocos if c is not teste and "def test_" not in c and len(c.strip()) >= 60]
    if outros:
        spec = outros[0]
    else:
        antes = texto[:texto.find(teste)]
        spec = re.sub(r"```[A-Za-z0-9_+-]*\s*$", "", antes).strip()
    if len(spec.strip()) < 60:
        raise ValueError("especificação ausente ou curta demais (< 60 caracteres)")
    return spec.strip() + "\n", teste.strip() + "\n"


def extrair_spec(texto: str) -> tuple[str, str | None]:
    """Spec obrigatória; teste do modelo opcional (só proposta)."""
    try:
        return extrair(texto)
    except ValueError:
        corpo = re.sub(r"```[A-Za-z0-9_+-]*", "", texto).strip()
        if len(corpo) < 60:
            raise ValueError("especificação ausente ou curta demais (< 60 caracteres)") from None
        return corpo[:6000] + "\n", None


def validar_teste(teste: str, o: dict) -> None:
    """Validação determinística; levanta ValueError com motivo legível pelo modelo."""
    if not 120 <= len(teste) <= 12000:
        raise ValueError(f"tamanho do teste fora de 120..12000: {len(teste)}")
    try:
        arv = ast.parse(teste)
    except SyntaxError as e:
        raise ValueError(f"teste não compila: {e}") from None
    mod = o["modulo"][:-3].replace("/", ".")
    permitidos_dc = {mod} | {c[:-3].replace("/", ".") for c in o.get("contexto", [])}
    for n in ast.walk(arv):
        if isinstance(n, ast.Import):
            for a in n.names:
                raiz = a.name.split(".")[0]
                if a.name not in permitidos_dc and raiz not in IMPORTS_OK:
                    raise ValueError(f"import proibido: {a.name}")
        elif isinstance(n, ast.ImportFrom):
            if n.level or not n.module:
                raise ValueError("import relativo proibido")
            if n.module not in permitidos_dc and n.module.split(".")[0] not in IMPORTS_OK:
                raise ValueError(f"import proibido: {n.module}")
        elif isinstance(n, ast.Name) and n.id in NOMES_PROIBIDOS:
            raise ValueError(f"nome proibido no teste: {n.id}")
        elif isinstance(n, ast.Attribute) and n.attr.startswith("__") and n.attr not in ("__name__",):
            raise ValueError(f"acesso dunder proibido: {n.attr}")
    if not any(isinstance(n, (ast.Import, ast.ImportFrom)) and
               (getattr(n, "module", None) in permitidos_dc or any(a.name in permitidos_dc for a in n.names))
               for n in ast.walk(arv)):
        raise ValueError(f"o teste não importa o módulo alvo {mod}")
    testes = [n for n in arv.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
    if not 2 <= len(testes) <= 8:
        raise ValueError(f"esperado 2..8 funções test_*, veio {len(testes)}")
    verif = sum(isinstance(n, ast.Assert) for n in ast.walk(arv)) + teste.count("pytest.raises")
    if verif < 3:
        raise ValueError("menos de 3 verificações (assert/pytest.raises)")


def ancoras(o: dict, k: int) -> str:
    """Asserções verdadeiras (revisadas) dos critérios 1..k, anexadas ao teste gerado."""
    mod = o["modulo"][:-3].replace("/", ".")
    out = ["\n\n# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---\n"]
    for j, codigo in enumerate(o.get("ancoras", [])[:k], 1):
        corpo = "\n".join("    " + linha if linha else "" for linha in codigo.splitlines())
        imp = "" if j in o.get("sem_import", []) else f"    from {mod} import {o['funcao']}\n"
        out.append(f"\ndef test_ancora_c{j}():\n    import pytest  # noqa: F401\n{imp}{corpo}\n")
    return "".join(out) if o.get("ancoras") else ""


def _put(path: Path, conteudo: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(conteudo, encoding="utf-8", newline="\n")


def planejar_um(base: Path, slots: dict[str, Path], *, chamar=None, oraculo=None, agora=None) -> dict | None:
    """Uma rodada de planejamento. Retorna o evento registrado ou None se nada a fazer."""
    if chamar is None:
        from dc.native.ia_tarefa import chamar
    if oraculo is None:
        from dc.native.oraculo_isolado import executar as oraculo
    paths = SimpleNamespace(state=base / "estado")
    rows = fila.listar(paths)
    ocupados = {t.get("recurso_preferido") for t in rows
                if t.get("projeto") == PROJETO and t["estado"] in (fila.PENDENTE, fila.EM_EXECUCAO)}
    livres = [s for s in MODELOS if s in slots and s not in ocupados]
    if not livres:
        return None
    esc = escolher(base, rows)
    if esc is None:
        try:  # objetivos escritos acabaram: necessidades reais do produto viram objetivos novos
            from dc.native import necessidades
            nec = necessidades.ciclo(base, slots, chamar=chamar, oraculo=oraculo)
            if nec is not None and nec.get("tipo") != "necessidade_nenhuma":
                return nec
        except Exception as e:  # noqa: BLE001
            _registro(base, {"tipo": "erro_necessidades", "motivo": f"{type(e).__name__}: {e}"[:1500]})
        ev = {"tipo": "sem_trabalho_viavel", "motivo": "todos os critérios concluídos, em andamento ou bloqueados;"
              " e nenhuma necessidade real (CI, integração) gerou objetivo novo"}
        ult = _eventos(base)[-1:] or [{}]
        if ult[0].get("tipo") != "sem_trabalho_viavel":  # impedimento explícito, registrado uma vez
            _registro(base, ev)
        return ev
    o, k, et = esc
    from dc.native import roteador  # slot/modelo por aprovações medidas por hora, não por parâmetros
    esc_r = roteador.escolher(base, [s for s in livres if s in MODELOS], "inicial")
    implementador, modelo_impl = esc_r if esc_r else (livres[0], MODELOS[livres[0]])
    # a nuvem escreve as melhores especificações e é rápida; senão, outro slot local
    ordem = ["nuvem", "ollama", "ps4"]
    planejador = next((s for s in ordem if s != implementador and s in slots and s in MODELOS), implementador)
    repo_impl = Path(slots[implementador])
    atual = REPO / o["modulo"]  # só código PUBLICADO; o slot pode ter sobras de tentativas reprovadas/canceladas
    codigo_atual = atual.read_text(encoding="utf-8") if atual.is_file() else None
    erro_ant = next((e.get("motivo") for e in reversed(_eventos(base))
                     if e.get("etapa") == et and e.get("tipo") in ("plano_recusado", "plano_inviavel")), None)
    sit = situacao(base, rows)[et]
    if sit["estado"] == "replanejar":
        rev = json.loads((base / "revisao_oraculo.json").read_text(encoding="utf-8"))
        ult = [v for kk, v in rev.items() if kk.startswith(et + "-v")]
        erro_ant = "O teste anterior não foi satisfeito após 4 refações; pode estar errado ou ambíguo. Erro final:\n" + \
                   (ult[-1].get("erro", "") if ult else "")
        _registro(base, {"tipo": "plano_inviavel", "etapa": et, "motivo": erro_ant[:3000]})
    v = sit["versoes"] + 1
    etapa_v = f"{et}-v{v}"
    nome = re.sub(r"[^a-z0-9]+", "_", etapa_v.lower()).strip("_")
    teste_rel, spec_rel = f"tests/test_{nome}.py", f"specs/dinamico/{nome}.md"
    oraculo_ancoras = ("import pytest  # noqa: F401\n" + ancoras(o, k)) if o.get("ancoras") else None
    if oraculo_ancoras:
        _put(REPO / teste_rel, oraculo_ancoras)
        try:
            red = oraculo(REPO, teste_rel, 300)
        finally:
            (REPO / teste_rel).unlink(missing_ok=True)
        if red.returncode == 0:  # implementação anterior já cobre o critério: nenhuma inferência gasta
            ev = {"tipo": "criterio_ja_atendido", "etapa": et, "motivo": "âncoras 1..k já passam no sandbox"}
            _registro(base, ev)
            return ev
    prompt = montar_prompt(o, k, codigo_atual, erro_ant)
    t0 = time.time()
    try:
        try:
            r = chamar(MODELOS[planejador], prompt, papel="raciocinio", timeout=2400)
        except PermissionError:  # guarda de privacidade da nuvem: o prompt fica no equipamento local
            local = next((s for s in ("ps4", "ollama") if s != implementador and s in slots), None)
            if local is None:
                raise
            planejador = local
            r = chamar(MODELOS[planejador], prompt, papel="raciocinio", timeout=2400)
        if oraculo_ancoras:
            # Oráculo = só âncoras revisadas (o 30B escreveu testes contraditórios/quebrados em 2 de 2 planos).
            # O teste do modelo vira proposta para revisão, sem bloquear a tarefa.
            spec, proposta = extrair_spec(r["texto"])
            if proposta:
                prop = _estado_dir(base) / "propostas" / f"{nome}.py"
                _put(prop, proposta)
            teste = oraculo_ancoras
        else:
            spec, teste = extrair(r["texto"])
            validar_teste(teste, o)
            if "test_ancora_" in teste:
                raise ValueError("o modelo não pode declarar funções test_ancora_*")
    except Exception as e:  # noqa: BLE001 - qualquer falha vira contexto para o próximo plano
        ev = {"tipo": "plano_recusado", "etapa": et, "planejador": MODELOS[planejador],
              "motivo": f"{type(e).__name__}: {e}"[:3000], "segundos": round(time.time() - t0, 1),
              "resposta_inicio": (locals().get("r") or {}).get("texto", "")[:1500]}
        _registro(base, ev)
        return ev
    hash_teste = hashlib.sha256(teste.encode()).hexdigest()
    if not oraculo_ancoras and any(e.get("hash_teste") == hash_teste for e in _eventos(base)):
        ev = {"tipo": "plano_recusado", "etapa": et, "motivo": "teste duplicado de plano anterior"}
        _registro(base, ev)
        return ev
    # teste vermelho: deve falhar contra o código atual no sandbox isolado
    _put(REPO / teste_rel, teste)
    try:
        red = oraculo(REPO, teste_rel, 300)
        if red.returncode == 0:
            raise ValueError("o teste já passa com o código atual (não exige trabalho novo)")
        if "SyntaxError" in (red.stdout or "") and teste_rel in (red.stdout or ""):
            raise ValueError("teste com erro de sintaxe no sandbox")
    except Exception as e:  # noqa: BLE001
        (REPO / teste_rel).unlink(missing_ok=True)
        ev = {"tipo": "plano_recusado", "etapa": et, "planejador": MODELOS[planejador],
              "motivo": f"{type(e).__name__}: {e}"[:3000]}
        _registro(base, ev)
        return ev
    for destino in {REPO, *map(Path, slots.values())}:
        _put(destino / teste_rel, teste)
        _put(destino / spec_rel, spec)
    _commit(REPO, [teste_rel, spec_rel], f"Planeja {etapa_v} (planejador {MODELOS[planejador]}, implementador {implementador})")
    contexto = [c for c in o.get("contexto", [])] + ([o["modulo"]] if codigo_atual else [])
    row = fila.pedir(paths, PROJETO, o["plataforma"], etapa_v, prioridade=50 + o.get("marco", 0),
                     max_tentativas=3, recurso_preferido=implementador,
                     criterios_aceite=[o["criterios"][k - 1], "oráculo congelado no planejamento (âncoras revisadas quando existem)",
                                       "não declarar execução de jogo"],
                     orcamento={"tipo": "ia_codigo", "spec": spec_rel, "oraculo": teste_rel, "saida": o["modulo"],
                                "modelo": modelo_impl, "contexto": contexto, "timeout_s": 2400,
                                "objetivo": o["id"], "marco": o.get("marco")})
    ev = {"tipo": "plano_enfileirado", "etapa": et, "versao": etapa_v, "tarefa": row["id"],
          "planejador": MODELOS[planejador], "implementador": implementador,
          "independente": planejador != implementador, "hash_teste": hash_teste,
          "segundos": round(time.time() - t0, 1)}
    _registro(base, ev)
    return ev


def _commit(repo: Path, arquivos: list[str], msg: str) -> None:
    for tentativa in range(5):
        a = subprocess.run(["git", "add", "--", *arquivos], cwd=repo, capture_output=True, timeout=30)
        c = subprocess.run(["git", "commit", "-q", "-m", msg, "--", *arquivos], cwd=repo, capture_output=True, timeout=30)
        if a.returncode == 0 and c.returncode == 0:
            return
        if b"index.lock" not in (a.stderr + c.stderr):
            return  # nada a commitar ou erro não transitório: arquivos continuam no disco
        time.sleep(2 + tentativa * 2)


def ciclo(base: Path, slots: dict[str, Path]) -> str:
    """Chamado pelo loop do worker; nunca bloqueia (planejamento roda em thread própria)."""
    global _thread, _ultimo
    with _trava:
        if _thread is not None and _thread.is_alive():
            return "planejando"
        if (base / "planejamento" / "PAUSAR").exists():
            return "pausado"
        if time.monotonic() - _ultimo < INTERVALO_S:
            return "aguardando"
        _ultimo = time.monotonic()

        def alvo():
            try:
                planejar_um(base, slots)
            except Exception as e:  # noqa: BLE001
                _registro(base, {"tipo": "erro_planejador", "motivo": f"{type(e).__name__}: {e}"[:2000]})
        _thread = threading.Thread(target=alvo, daemon=True, name="planejador-aberto")
        _thread.start()
        return "iniciado"
