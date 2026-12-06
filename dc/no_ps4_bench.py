"""Benchmark real do nó PS4 contra as IAs locais atuais, pelo MESMO caminho que os agentes usam (o gateway).

Mede: velocidade (tok/s e latência), raciocínio, programação (testes escondidos), revisão de código,
chamadas de ferramentas, tradução, e as provas da Empresa Virtual (empresa_lab: B02, G02, D15).
Regra de aprovação (ganho comprovado): um modelo do PS4 só recebe um papel se tirar nota >= à IA que
já faz esse papel hoje (Ollama) e >= 0,6 absoluto. Aprovado, ele roda em paralelo com a placa do PC,
então é capacidade nova; reprovado, o papel continua exatamente como está.

    python -m dc.no_ps4_bench                  (todos os modelos; o gateway precisa estar rodando)
    python -m dc.no_ps4_bench --modelos ps4-9b --sem-empresa
    python -m dc.no_ps4_bench --aplicar        (grava competencias.json com o que foi aprovado)
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import no_ps4

NOTA_MINIMA = 0.6
FERRAMENTAS = [
    {"type": "function", "function": {"name": "ler_arquivo", "description": "Lê um arquivo do repositório",
     "parameters": {"type": "object", "properties": {"caminho": {"type": "string"}}, "required": ["caminho"]}}},
    {"type": "function", "function": {"name": "rodar_testes", "description": "Roda os testes pytest de um alvo",
     "parameters": {"type": "object", "properties": {"alvo": {"type": "string"}}, "required": ["alvo"]}}},
    {"type": "function", "function": {"name": "buscar_texto", "description": "Procura um texto numa pasta",
     "parameters": {"type": "object", "properties": {"padrao": {"type": "string"}, "pasta": {"type": "string"}},
                    "required": ["padrao", "pasta"]}}},
]


# ----------------------------------------------------------------------------- casos
def _resposta_final(t: str) -> str:
    m = re.findall(r"RESPOSTA\s*:\s*(.+)", t, flags=re.I)
    return (m[-1] if m else t.strip().splitlines()[-1] if t.strip() else "").strip().strip(".*` ").lower()


RACIOCINIO = [
    ("Um trem sai às 14:40 e a viagem dura 3 horas e 35 minutos. A que horas chega? Formato HH:MM.", {"18:15"}),
    ("Quantos inteiros de 1 a 1000 são divisíveis por 7 mas não por 11?", {"130"}),
    ("Quanto é 0x2AB menos 0x155, em decimal?", {"342"}),
    ("Se 5 máquinas fazem 5 peças em 5 minutos, quantos minutos 100 máquinas levam para fazer 100 peças?",
     {"5", "5 minutos"}),
    ("Ana é mais velha que Bia. Carla é mais nova que Bia. Dora é mais velha que Ana. Quem é a segunda mais nova?",
     {"bia"}),
]

PROGRAMACAO = [
    ("clamp16", "Escreva em Python `def clamp16(x: int) -> int` que satura x para o intervalo de int16 com sinal.",
     "assert clamp16(5)==5\nassert clamp16(40000)==32767\nassert clamp16(-40000)==-32768\nassert clamp16(-32768)==-32768"),
    ("fnv1a64", "Escreva em Python `def fnv1a64(data: bytes) -> int`: FNV-1a de 64 bits byte a byte "
     "(offset 0xcbf29ce484222325, primo 0x100000001b3).",
     "assert fnv1a64(b'')==0xcbf29ce484222325\nassert fnv1a64(b'a')==0xaf63dc4c8601ec8c\n"
     "assert fnv1a64(b'foobar')==0x85944171f73967e8"),
    ("tempo_retry", "Escreva em Python `def tempo_retry(v) -> float`: converte o cabeçalho HTTP Retry-After "
     "(string de segundos) em float; None ou texto inválido devolvem 5.0; negativo vira 0.0.",
     "assert tempo_retry('3')==3.0\nassert tempo_retry(None)==5.0\nassert tempo_retry('x')==5.0\n"
     "assert tempo_retry('-2')==0.0"),
    ("mesclar", "Escreva em Python `def mesclar(intervalos: list[tuple[int,int]]) -> list[tuple[int,int]]` que junta "
     "intervalos fechados que se sobrepõem ou se tocam, devolvendo ordenado.",
     "assert mesclar([])==[]\nassert mesclar([(5,7),(1,3),(2,4)])==[(1,4),(5,7)]\n"
     "assert mesclar([(1,2),(2,3)])==[(1,3)]\nassert mesclar([(1,10),(2,3)])==[(1,10)]"),
]

REVISAO = [
    ("def soma(lista):\n    total = 0\n    for i in range(1, len(lista)):\n        total += lista[i]\n    return total\n", 3),
    ("def junta(item, destino=[]):\n    destino.append(item)\n    return destino\n", 1),
    ("def le(buf):\n    i = 0\n    out = []\n    while i <= len(buf):\n        out.append(buf[i])\n        i += 1\n"
     "    return out\n", 4),
    ("def eh_admin(nome):\n    papel = carregar(nome)\n    if papel is 'admin':\n        return True\n    return False\n", 3),
]

FERRAMENTAS_CASOS = [
    ("Rode os testes de tests/test_no_ps4.py.", "rodar_testes", {"alvo": "test_no_ps4"}),
    ("Procure o texto XGKICK na pasta runtime/src.", "buscar_texto", {"padrao": "XGKICK", "pasta": "runtime/src"}),
    ("Mostre o conteúdo de dc/no_ps4.py.", "ler_arquivo", {"caminho": "dc/no_ps4.py"}),
]

TRADUCAO = [
    ("Press ⟦1⟧ to open the map.", ["⟦1⟧"], ["mapa"]),
    ("You found {count} red orbs!", ["{count}"], ["orbe"]),
    ("Save failed: %s", ["%s"], ["salv", "grav"]),
]

PROIBIDOS = {"open", "exec", "eval", "compile", "__import__", "input", "globals", "locals", "getattr", "setattr",
             "breakpoint", "exit", "quit"}
IMPORTS_OK = {"math", "re", "itertools", "collections", "functools", "typing", "struct", "operator"}


def codigo_seguro(src: str) -> tuple[bool, str]:
    """O código vem de um modelo: só roda se for Python simples (sem arquivos, rede, processos ou eval)."""
    try:
        arvore = ast.parse(src)
    except SyntaxError as e:
        return False, f"sintaxe: {e}"
    for n in ast.walk(arvore):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            nomes = [a.name.split(".")[0] for a in n.names] if isinstance(n, ast.Import) else [(n.module or "").split(".")[0]]
            if any(x not in IMPORTS_OK for x in nomes):
                return False, f"import proibido: {nomes}"
        if isinstance(n, ast.Name) and n.id in PROIBIDOS:
            return False, f"nome proibido: {n.id}"
        if isinstance(n, ast.Attribute) and n.attr.startswith("__"):
            return False, f"atributo proibido: {n.attr}"
    return True, ""


def extrair_codigo(t: str) -> str:
    blocos = re.findall(r"```(?:python|py)?\s*\n(.*?)```", t, flags=re.S)
    return max(blocos, key=len) if blocos else t


def rodar_testes_escondidos(src: str, testes: str) -> tuple[bool, str]:
    ok, motivo = codigo_seguro(src)
    if not ok:
        return False, motivo
    with tempfile.TemporaryDirectory() as d:
        arq = Path(d) / "caso.py"
        arq.write_text(src + "\n\n" + testes + "\n", "utf-8")
        try:
            r = subprocess.run([sys.executable, "-I", str(arq)], cwd=d, capture_output=True, text=True, timeout=15)
        except subprocess.TimeoutExpired:
            return False, "tempo esgotado"
    return r.returncode == 0, (r.stderr or "")[-200:]


# ----------------------------------------------------------------------------- chamada
def chamar(gateway: str, modelo: str, papel: str, usuario: str, *, max_tokens=1024, extra=None, timeout=3600):
    corpo = {"model": modelo, "max_tokens": max_tokens, "temperature": 0,
             "messages": [{"role": "system", "content": no_ps4.PAPEIS[papel]}, {"role": "user", "content": usuario}],
             **(extra or {})}
    r = urllib.request.Request(gateway + "/v1/chat/completions", json.dumps(corpo).encode(),
                               {"Content-Type": "application/json", "X-Projeto": "dc", "X-Papel": papel})
    t0 = time.monotonic()
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        dados = json.load(resp)
    return dados, time.monotonic() - t0


def _texto(d: dict) -> str:
    return no_ps4.limpar_resposta(d["choices"][0]["message"].get("content") or "")


def suite(gateway: str, modelo: str, log) -> dict:
    res: dict[str, list] = {}

    def caso(nome, papel, fn):
        try:
            ok, detalhe, seg, backend = fn()
        except Exception as e:  # erro de rede/modelo conta como reprovação, com motivo
            ok, detalhe, seg, backend = False, f"erro: {e}"[:200], 0.0, "?"
        res.setdefault(papel, []).append({"caso": nome, "ok": ok, "detalhe": detalhe, "s": round(seg, 1),
                                          "backend": backend})
        log(f"  {papel:11} {nome:14} {'OK ' if ok else 'ERR'} {seg:6.1f}s {backend}")

    for i, (p, aceitas) in enumerate(RACIOCINIO):
        def f(p=p, aceitas=aceitas):
            d, s = chamar(gateway, modelo, "raciocinio", p, max_tokens=1500)
            r = _resposta_final(_texto(d))
            return r in aceitas, r[:60], s, d.get("x_no", {}).get("backend", "")
        caso(f"r{i + 1}", "raciocinio", f)
    for nome, pedido, testes in PROGRAMACAO:
        def f(pedido=pedido, testes=testes):
            d, s = chamar(gateway, modelo, "codigo", pedido)
            ok, det = rodar_testes_escondidos(extrair_codigo(_texto(d)), testes)
            return ok, det, s, d.get("x_no", {}).get("backend", "")
        caso(nome, "codigo", f)
    for i, (src, linha) in enumerate(REVISAO):
        def f(src=src, linha=linha):
            numerado = "\n".join(f"{n + 1}: {l}" for n, l in enumerate(src.splitlines()))
            d, s = chamar(gateway, modelo, "revisao", "Código (linhas numeradas):\n" + numerado)
            t = _texto(d).lower()
            ok = bool(re.search(rf"(linha|line|l\.?)\s*#?\s*{linha}\b|^\W*{linha}\s*[:.)\-]", t, flags=re.M))
            return ok, t[:80].replace("\n", " "), s, d.get("x_no", {}).get("backend", "")
        caso(f"v{i + 1}", "revisao", f)
    for pedido, nome_f, esperado in FERRAMENTAS_CASOS:
        def f(pedido=pedido, nome_f=nome_f, esperado=esperado):
            d, s = chamar(gateway, modelo, "ferramentas", pedido, extra={"tools": FERRAMENTAS})
            chamadas = d["choices"][0]["message"].get("tool_calls") or []
            if not chamadas:
                return False, "não chamou ferramenta", s, d.get("x_no", {}).get("backend", "")
            fn = chamadas[0]["function"]
            args = fn.get("arguments") or "{}"
            args = json.loads(args) if isinstance(args, str) else args
            ok = fn.get("name") == nome_f and all(v in str(args.get(k, "")) for k, v in esperado.items())
            return ok, f"{fn.get('name')} {args}"[:100], s, d.get("x_no", {}).get("backend", "")
        caso(nome_f, "ferramentas", f)
    for src, marcas, palavras in TRADUCAO:
        def f(src=src, marcas=marcas, palavras=palavras):
            d, s = chamar(gateway, modelo, "traducao", src, max_tokens=200)
            t = _texto(d)
            ok = all(m in t for m in marcas) and any(w in t.lower() for w in palavras) and t.strip() != src
            return ok, t[:80], s, d.get("x_no", {}).get("backend", "")
        caso(src[:14], "traducao", f)
    return res


def velocidade(gateway: str, modelo: str, vezes=3) -> dict:
    medidas = []
    for _ in range(vezes):
        d, s = chamar(gateway, modelo, "pesquisa", "Liste, numerados de 1 a 40, nomes de ferramentas de emulação "
                      "e engenharia reversa, um por linha, sem explicação.", max_tokens=400)
        saida = (d.get("usage") or {}).get("completion_tokens") or 0
        medidas.append({"s": round(s, 2), "tokens": saida, "tok_s": round(saida / s, 2) if s and saida else None,
                        "backend": d.get("x_no", {}).get("backend", "")})
    validas = [m["tok_s"] for m in medidas if m["tok_s"]]
    return {"medidas": medidas, "tok_s_medio": round(sum(validas) / len(validas), 2) if validas else None}


# ----------------------------------------------------------------------------- Empresa Virtual
LAB_PAPEL = {"B02": "codigo", "D15": "codigo", "G02": "revisao"}


def empresa(gateway: str, modelo: str, repo: Path, log) -> dict:
    """Provas da Empresa Virtual (empresa_lab.run_task), com o modelo do gateway no lugar do Ollama."""
    from . import empresa_lab as lab
    from .empresa_virtual import catalogo
    perfis = {p["id"]: p for p in catalogo()["perfis"]}

    def call(profile, _model, prompt):
        system = ("Você é " + str(profile.get("papel", profile["id"])) + ". " + str(profile.get("missao", "")) +
                  "\nResponda apenas JSON. Não use ferramentas externas nem imports; o controlador verifica os resultados.")
        corpo = {"model": modelo, "temperature": 0, "max_tokens": 4096,
                 "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
        r = urllib.request.Request(gateway + "/v1/chat/completions", json.dumps(corpo).encode(),
                                   {"Content-Type": "application/json", "X-Projeto": "dc"})
        with urllib.request.urlopen(r, timeout=3600) as resp:
            t = no_ps4.limpar_resposta(json.load(resp)["choices"][0]["message"].get("content") or "")
        m = re.search(r"\{.*\}", t, flags=re.S)
        parsed = json.loads(m.group(0) if m else t)
        if not isinstance(parsed, dict):
            raise ValueError("JSON não é objeto")
        return parsed

    saida = {}
    for tarefa, (_caso, perfil) in lab.LAB_TASKS.items():
        t0 = time.monotonic()
        try:
            r = lab.run_task({"id": tarefa}, perfis[perfil], repo, call=call, models=[modelo])
            ok = bool(r.get("ok"))
        except Exception as e:
            r, ok = {"stdout": f"erro: {e}"}, False
        saida[tarefa] = {"ok": ok, "papel": LAB_PAPEL.get(perfil, "codigo"), "s": round(time.monotonic() - t0, 1),
                         "evidencia": r.get("lab_evidence", "")}
        log(f"  empresa     {tarefa:14} {'OK ' if ok else 'ERR'} {saida[tarefa]['s']:6.1f}s")
    return saida


# ----------------------------------------------------------------------------- notas e aprovação
def notas(resultado: dict) -> dict[str, float]:
    por_papel: dict[str, list[bool]] = {}
    for papel, casos in resultado.get("suite", {}).items():
        por_papel.setdefault(papel, []).extend(c["ok"] for c in casos)
    for r in resultado.get("empresa", {}).values():
        por_papel.setdefault(r["papel"], []).append(r["ok"])
    return {p: round(sum(v) / len(v), 3) for p, v in por_papel.items() if v}


def decidir(resultados: dict[str, dict], cfg: dict) -> dict:
    """Papel -> lista ordenada de backends aprovados. O titular (Ollama de hoje) fica sempre por último."""
    comp = {}
    for papel in no_ps4.PAPEIS:
        titular = cfg["ollama_padrao"].get(papel)
        nota_titular = notas(resultados.get(f"ollama:{titular}", {})).get(papel)
        candidatos = []
        for nome, r in resultados.items():
            if not nome.startswith("ps4-"):
                continue
            n = notas(r).get(papel)
            if n is None:
                continue
            ps4_de_verdade = all(c.get("backend", "").startswith("ps4") for c in r.get("suite", {}).get(papel, []))
            aprovado = ps4_de_verdade and n >= NOTA_MINIMA and (nota_titular is None or n >= nota_titular)
            candidatos.append({"backend": "ps4", "modelo": nome, "nota": n, "nota_titular": nota_titular,
                               "tok_s": (r.get("velocidade") or {}).get("tok_s_medio"), "aprovado": aprovado,
                               "motivo": "" if aprovado else ("caiu para o Ollama durante a prova" if not ps4_de_verdade
                                                               else "nota abaixo do titular ou do mínimo")})
        candidatos.sort(key=lambda c: (not c["aprovado"], -c["nota"], -(c["tok_s"] or 0)))
        comp[papel] = candidatos + [{"backend": "ollama", "modelo": titular, "nota": nota_titular, "aprovado": True,
                                     "titular": True}]
    return comp


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m dc.no_ps4_bench")
    ap.add_argument("--gateway", default=None)
    ap.add_argument("--modelos", default="ps4-9b,ps4-27b", help="aliases do PS4 a medir")
    ap.add_argument("--sem-titular", action="store_true", help="não mede de novo os modelos do Ollama de hoje")
    ap.add_argument("--sem-empresa", action="store_true")
    ap.add_argument("--aplicar", action="store_true", help="grava competencias.json com o que foi aprovado")
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[1]))
    a = ap.parse_args(argv)
    cfg = no_ps4.carregar_config()
    gw = a.gateway or f"http://127.0.0.1:{cfg['porta_gateway']}"
    alvos = [m for m in a.modelos.split(",") if m]
    if not a.sem_titular:   # cada modelo roda inteiro antes do próximo: nenhuma troca desnecessária no console
        alvos += [f"ollama:{m}" for m in dict.fromkeys(cfg["ollama_padrao"].values())]
    pasta = no_ps4.pasta() / "bench"
    pasta.mkdir(exist_ok=True)
    log_f = open(pasta / f"bench_{time.strftime('%Y%m%d_%H%M%S')}.log", "w", encoding="utf-8")

    def log(msg):
        print(msg, flush=True)
        log_f.write(msg + "\n")
        log_f.flush()

    resultados = {}
    for alvo in alvos:
        log(f"== {alvo}")
        r = {"velocidade": velocidade(gw, alvo)}
        log(f"  velocidade  {r['velocidade']['tok_s_medio']} tok/s")
        r["suite"] = suite(gw, alvo, log)
        if not a.sem_empresa:
            r["empresa"] = empresa(gw, alvo, Path(a.repo), log)
        r["notas"] = notas(r)
        log(f"  notas {r['notas']}")
        resultados[alvo] = r
    comp = decidir(resultados, cfg)
    saida = pasta / f"bench_{time.strftime('%Y%m%d_%H%M%S')}.json"
    saida.write_text(json.dumps({"resultados": resultados, "competencias": comp}, ensure_ascii=False, indent=1), "utf-8")
    log(f"relatório: {saida}")
    for papel, lista in comp.items():
        aprov = [c["modelo"] for c in lista if c["aprovado"] and not c.get("titular")]
        log(f"  {papel:11} -> {', '.join(aprov) or 'fica no Ollama (' + str(lista[-1]['modelo']) + ')'}")
    if a.aplicar:
        (no_ps4.pasta() / "competencias.json").write_text(json.dumps(comp, ensure_ascii=False, indent=1), "utf-8")
        log("competencias.json gravado: o roteador auto:<papel> já usa o resultado")


if __name__ == "__main__":
    sys.exit(main())
