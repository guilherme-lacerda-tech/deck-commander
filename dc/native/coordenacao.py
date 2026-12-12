"""Coordenação persistente Claude ↔ Codex (sem o dono como intermediário).

Tudo em <base>/coordenacao/ (arquivos JSON pequenos, escrita atômica, trava por arquivo):
  reivindicacoes.json  quem está mexendo em quais caminhos do repo (expira sozinha)
  recursos.json        reservas de capacidade: ollama, ps4, nuvem, deck, gpu (expira sozinha)
  handoff/entrada/     builds executáveis entregues pelo Codex (um JSON cada; ver HANDOFF_CAMPOS)
  handoff/consumidos/  já recebidos pelo Commander Remaster · handoff/rejeitados/ inválidos (+ .motivo)
  mural.jsonl          avisos livres entre agentes (append-only)

CLI (o Codex usa o mesmo):
  python -m dc.native.coordenacao reivindicar codex dc/ps4/loader.py dc/ps4/hle --horas 6 --motivo "port BB"
  python -m dc.native.coordenacao liberar codex [caminho...]
  python -m dc.native.coordenacao reservar codex ollama --min 90 --motivo "compilação"
  python -m dc.native.coordenacao estado
  python -m dc.native.coordenacao avisar codex "texto"
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path

BASE = Path(os.environ.get("DC_RETOMADA_DIR", r"C:\dev\dc-consolida\work\retomada-local"))
RECURSOS = ("ollama", "ps4", "nuvem", "deck", "gpu")
HANDOFF_CAMPOS = ("jogo", "plataforma", "versao", "commit", "build", "dependencias", "logs", "testes",
                  "fps", "problemas", "proximas_melhorias")


def _dir(base: Path) -> Path:
    d = base / "coordenacao"
    for sub in ("handoff/entrada", "handoff/consumidos", "handoff/rejeitados"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    return d


@contextmanager
def _trava(base: Path, nome: str, espera: float = 20.0):
    p = _dir(base) / f".{nome}.trava"
    fim = time.time() + espera
    while True:
        try:
            fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            try:
                if time.time() - p.stat().st_mtime > 60:  # trava órfã de processo morto
                    p.unlink(missing_ok=True)
                    continue
            except OSError:
                pass
            if time.time() > fim:
                raise TimeoutError(f"trava {nome} ocupada")
            time.sleep(0.1)
    try:
        yield
    finally:
        os.close(fd)
        p.unlink(missing_ok=True)


def _ler(p: Path) -> list[dict]:
    try:
        return json.loads(p.read_text("utf-8"))
    except (OSError, ValueError):
        return []


def _gravar(p: Path, dados) -> None:
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), "utf-8")
    os.replace(tmp, p)


def _vivas(lista: list[dict], agora: float) -> list[dict]:
    return [r for r in lista if r.get("expira", 0) > agora]


def _norm(c: str) -> str:
    return c.replace("\\", "/").strip("/")


def _sobrepoe(a: str, b: str) -> bool:
    a, b = _norm(a), _norm(b)
    return a == b or a.startswith(b + "/") or b.startswith(a + "/") or not a or not b


def reivindicar(base: Path, agente: str, caminhos: list[str], horas: float = 4, motivo: str = "",
                agora: float | None = None) -> list[dict]:
    """Registra a posse; devolve os conflitos com OUTROS agentes (vazio = posse concedida)."""
    agora = agora or time.time()
    with _trava(base, "reivindicacoes"):
        p = _dir(base) / "reivindicacoes.json"
        lista = _vivas(_ler(p), agora)
        conf = [r for r in lista if r["agente"] != agente and any(_sobrepoe(c, x) for c in caminhos for x in r["caminhos"])]
        if conf:
            return conf
        lista = [r for r in lista if not (r["agente"] == agente and set(map(_norm, r["caminhos"])) == set(map(_norm, caminhos)))]
        lista.append({"agente": agente, "caminhos": [_norm(c) for c in caminhos], "motivo": motivo,
                      "desde": agora, "expira": agora + horas * 3600})
        _gravar(p, lista)
        return []


def conflitos(base: Path, agente: str, caminhos: list[str], agora: float | None = None) -> list[dict]:
    agora = agora or time.time()
    lista = _vivas(_ler(_dir(base) / "reivindicacoes.json"), agora)
    return [r for r in lista if r["agente"] != agente and any(_sobrepoe(c, x) for c in caminhos for x in r["caminhos"])]


def liberar(base: Path, agente: str, caminhos: list[str] | None = None) -> int:
    with _trava(base, "reivindicacoes"):
        p = _dir(base) / "reivindicacoes.json"
        lista = _ler(p)
        fica = [r for r in lista if not (r["agente"] == agente and
                                         (not caminhos or set(map(_norm, caminhos)) & set(r["caminhos"])))]
        _gravar(p, fica)
        return len(lista) - len(fica)


def reservar(base: Path, agente: str, recurso: str, minutos: float, motivo: str = "",
             agora: float | None = None) -> dict | None:
    """Reserva exclusiva de capacidade. Devolve a reserva de outro agente que impede, ou None se concedida."""
    if recurso not in RECURSOS:
        raise ValueError(f"recurso desconhecido: {recurso}")
    agora = agora or time.time()
    with _trava(base, "recursos"):
        p = _dir(base) / "recursos.json"
        lista = _vivas(_ler(p), agora)
        outro = next((r for r in lista if r["recurso"] == recurso and r["agente"] != agente), None)
        if outro:
            return outro
        lista = [r for r in lista if not (r["recurso"] == recurso and r["agente"] == agente)]
        lista.append({"agente": agente, "recurso": recurso, "motivo": motivo, "desde": agora,
                      "expira": agora + minutos * 60})
        _gravar(p, lista)
        return None


def devolver(base: Path, agente: str, recurso: str) -> None:
    with _trava(base, "recursos"):
        p = _dir(base) / "recursos.json"
        _gravar(p, [r for r in _ler(p) if not (r["recurso"] == recurso and r["agente"] == agente)])


def livre_para(base: Path, agente: str, recurso: str, agora: float | None = None) -> bool:
    """True se nenhum OUTRO agente reservou o recurso (o worker consulta antes de cada tarefa)."""
    agora = agora or time.time()
    return not any(r["recurso"] == recurso and r["agente"] != agente
                   for r in _vivas(_ler(_dir(base) / "recursos.json"), agora))


def avisar(base: Path, agente: str, texto: str) -> None:
    with (_dir(base) / "mural.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": time.time(), "agente": agente, "texto": texto}, ensure_ascii=False) + "\n")


def validar_handoff(d: dict) -> list[str]:
    erros = [f"campo ausente: {c}" for c in HANDOFF_CAMPOS if c not in d]
    if d.get("plataforma") not in (None, "ps2", "ps3", "ps4", "ps1", "psp", "x360", "outros"):
        erros.append("plataforma inválida")
    b = d.get("build") or {}
    if not isinstance(b, dict) or not b.get("caminho_deck") or not b.get("comando"):
        erros.append("build precisa de caminho_deck e comando (como iniciar o port no Deck)")
    if not d.get("executavel_confirmado"):
        erros.append("executavel_confirmado precisa ser true (o build abriu e rodou de fato)")
    return erros


def receber_handoffs(base: Path) -> list[dict]:
    """Move cada handoff válido para consumidos/ e devolve-os; inválidos vão para rejeitados/ com o motivo."""
    d = _dir(base) / "handoff"
    novos = []
    for p in sorted((d / "entrada").glob("*.json")):
        if time.time() - p.stat().st_mtime < 5:  # ainda sendo gravado
            continue
        try:
            h = json.loads(p.read_text("utf-8"))
            erros = validar_handoff(h) if isinstance(h, dict) else ["não é um objeto JSON"]
        except (OSError, ValueError) as e:
            h, erros = None, [f"JSON ilegível: {e}"]
        if erros:
            os.replace(p, d / "rejeitados" / p.name)
            (d / "rejeitados" / (p.stem + ".motivo")).write_text("\n".join(erros), "utf-8")
            avisar(base, "remaster", f"handoff {p.name} rejeitado: {'; '.join(erros)}")
            continue
        h["_id"], h["_recebido"] = p.stem, time.time()
        os.replace(p, d / "consumidos" / p.name)
        novos.append(h)
    return novos


def estado(base: Path) -> dict:
    agora = time.time()
    d = _dir(base)
    return {"reivindicacoes": _vivas(_ler(d / "reivindicacoes.json"), agora),
            "recursos": _vivas(_ler(d / "recursos.json"), agora),
            "handoff_pendentes": [p.name for p in (d / "handoff" / "entrada").glob("*.json")]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="coordenacao")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("reivindicar"); r.add_argument("agente"); r.add_argument("caminhos", nargs="+")
    r.add_argument("--horas", type=float, default=4); r.add_argument("--motivo", default="")
    lb = sub.add_parser("liberar"); lb.add_argument("agente"); lb.add_argument("caminhos", nargs="*")
    rs = sub.add_parser("reservar"); rs.add_argument("agente"); rs.add_argument("recurso")
    rs.add_argument("--min", type=float, default=60); rs.add_argument("--motivo", default="")
    dv = sub.add_parser("devolver"); dv.add_argument("agente"); dv.add_argument("recurso")
    av = sub.add_parser("avisar"); av.add_argument("agente"); av.add_argument("texto")
    sub.add_parser("estado")
    a = ap.parse_args(argv)
    if a.cmd == "reivindicar":
        c = reivindicar(BASE, a.agente, a.caminhos, a.horas, a.motivo)
        print(json.dumps({"concedida": not c, "conflitos": c}, ensure_ascii=False)); return 1 if c else 0
    if a.cmd == "liberar":
        print(liberar(BASE, a.agente, a.caminhos or None)); return 0
    if a.cmd == "reservar":
        o = reservar(BASE, a.agente, a.recurso, a.min, a.motivo)
        print(json.dumps({"concedida": o is None, "ocupado_por": o}, ensure_ascii=False)); return 1 if o else 0
    if a.cmd == "devolver":
        devolver(BASE, a.agente, a.recurso); return 0
    if a.cmd == "avisar":
        avisar(BASE, a.agente, a.texto); return 0
    print(json.dumps(estado(BASE), ensure_ascii=False, indent=1)); return 0


if __name__ == "__main__":
    sys.exit(main())
