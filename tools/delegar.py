"""Delega uma peça de código a um modelo local pelo gateway (PS4 ou Ollama) e valida com um teste-oráculo.

    python tools/delegar.py <spec.md> <tests/test_oraculo.py> <arquivo_saida.py> <modelo> [--contexto a.py b.py] [--tentativas 3]

modelo: ps4-9b | ps4-27b | ollama:<tag> | auto:codigo. Cada tentativa recebe o erro do pytest anterior.
O oráculo nunca é alterado. Saída: JSON com backend real, tempos, tentativas e resultado; métricas em
work/retomada-local/metricas.jsonl.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

GATEWAY = os.environ.get("DC_GATEWAY", "http://127.0.0.1:8091/v1/chat/completions")
METRICAS = Path(os.environ.get("DC_RETOMADA_DIR", r"C:\dev\dc-consolida\work\retomada-local")) / "metricas.jsonl"
SISTEMA = ("Você é um programador Python sênior. Responda SOMENTE com um único bloco ```python``` contendo o arquivo "
           "completo pedido, biblioteca padrão do Python 3.11, sem explicações fora do bloco.")


def _codigo(texto: str) -> str:
    """Escolhe o bloco de código: entre os candidatos (cada bloco ```...``` e o trecho do 1º ``` ao último),
    fica o mais longo que compila; se nenhum compilar, o 1º bloco."""
    texto = re.sub(r"^\s*<think>.*?</think>", "", texto, count=1, flags=re.S)
    cands = [m.group(1) for m in re.finditer(r"```(?:python|py)?[ \t]*\n(.*?)```", texto, re.S)]
    inicio = re.search(r"```(?:python|py)?[ \t]*\n", texto)
    if inicio:  # do 1º ``` até cada ``` seguinte (código com ``` dentro de strings)
        cands += [texto[inicio.end():f.start()] for f in re.finditer(r"```", texto) if f.start() > inicio.end()]
    if not cands:
        cands = [texto]
    validos = []
    for c in cands:
        try:
            compile(c, "<candidato>", "exec")
            validos.append(c)
        except SyntaxError:
            pass
    escolhido = max(validos, key=len) if validos else cands[0]
    return escolhido.strip() + "\n"


def _chamar(modelo: str, prompt: str, timeout: float = 1800) -> dict:
    corpo = {"model": modelo, "temperature": 0.2, "max_tokens": 8192,
             "messages": [{"role": "system", "content": SISTEMA}, {"role": "user", "content": prompt}]}
    req = urllib.request.Request(GATEWAY, json.dumps(corpo).encode(), {"Content-Type": "application/json",
                                                                         "X-Projeto": "dc", "X-Papel": "codigo"})
    t = time.monotonic()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    return {"texto": d["choices"][0]["message"]["content"] or "", "backend": d.get("x_no", {}).get("backend", "desconhecido"),
            "segundos": round(time.monotonic() - t, 1), "tokens_saida": (d.get("usage") or {}).get("completion_tokens", 0)}


def delegar(spec: Path, oraculo: Path, saida: Path, modelo: str, contexto: list[Path], tentativas: int, repo: Path) -> dict:
    erro = None
    historico = []
    inicio = time.monotonic()
    for n in range(1, tentativas + 1):
        partes = [f"TAREFA:\n{spec.read_text(encoding='utf-8')}",
                  f"TESTE-ORÁCULO (deve passar, não pode ser alterado) {oraculo.as_posix()}:\n{oraculo.read_text(encoding='utf-8')}"]
        for c in contexto:
            partes.append(f"CONTEXTO {c.as_posix()}:\n{c.read_text(encoding='utf-8')[:12000]}")
        if erro:
            partes.append(f"ERRO DA TENTATIVA ANTERIOR (corrija):\n{erro[-3500:]}")
        partes.append(f"Escreva o arquivo completo {saida.as_posix()}.")
        try:
            r = _chamar(modelo, "\n\n".join(partes))
        except Exception as e:  # gateway/console fora: registra e tenta de novo
            erro = f"chamada falhou: {type(e).__name__}: {e}"
            historico.append({"tentativa": n, "erro": erro})
            continue
        (repo / saida).parent.mkdir(parents=True, exist_ok=True)
        (repo / saida).write_text(_codigo(r["texto"]), encoding="utf-8", newline="\n")
        t = time.monotonic()
        p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(oraculo)],
                           cwd=repo, capture_output=True, text=True, timeout=600)
        ok = p.returncode == 0
        ultima = (p.stdout + p.stderr).strip().splitlines()[-1:] or [""]
        historico.append({"tentativa": n, "backend": r["backend"], "inferencia_s": r["segundos"],
                          "tokens_saida": r["tokens_saida"], "pytest_s": round(time.monotonic() - t, 1), "resultado": ultima[0][:200]})
        if ok:
            break
        erro = (p.stdout + p.stderr)
    res = {"saida": saida.as_posix(), "modelo_pedido": modelo, "passou": bool(historico) and "passed" in historico[-1].get("resultado", "")
           and "failed" not in historico[-1].get("resultado", ""), "tentativas": historico,
           "total_s": round(time.monotonic() - inicio, 1)}
    METRICAS.parent.mkdir(parents=True, exist_ok=True)
    with METRICAS.open("a", encoding="utf-8") as f:
        backend = next((t["backend"] for t in reversed(historico) if t.get("backend")), None)
        equip = (backend or modelo).split(":")[0]
        f.write(json.dumps({"ts": time.time(), "tipo": "ia_local", "tarefa": saida.as_posix(), "equipamento": equip,
                            "modelo": modelo, "backend": backend, "duracao_s": res["total_s"],
                            "inferencia_s": round(sum(t.get("inferencia_s", 0) for t in historico), 1),
                            "tokens_saida": sum(t.get("tokens_saida", 0) for t in historico),
                            "teste": f"pytest {oraculo.as_posix()}", **res}, ensure_ascii=False) + "\n")
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("spec"); ap.add_argument("oraculo"); ap.add_argument("saida"); ap.add_argument("modelo")
    ap.add_argument("--contexto", nargs="*", default=[]); ap.add_argument("--tentativas", type=int, default=3)
    ap.add_argument("--repo", default=".")
    a = ap.parse_args(argv)
    res = delegar(Path(a.spec), Path(a.oraculo), Path(a.saida), a.modelo, [Path(c) for c in a.contexto], a.tentativas, Path(a.repo))
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res["passou"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
