"""Empresa Virtual multiprojeto (pedido 12/12): a MESMA fila atende Deck Commander e GL Games.

Frentes (cada tarefa pertence a uma; tarefas antigas são classificadas pelo arquivo de saída):
  dc-produto, dc-ports, dc-traducao, dc-remaster  -> empresa deck-commander
  gl-roblox, gl-uefn                              -> empresa gl-games

Divisão dos recursos: cotas indicativas por empresa (padrão 60/40), DINÂMICAS — quem não tem tarefa pronta não
segura recurso (a outra usa tudo), nada em andamento é interrompido (só a próxima reserva é decidida aqui).
Critério: a empresa com tarefa pronta que está mais abaixo da sua cota (reservas das últimas 6 h) leva a vez;
dentro da empresa vale a prioridade da tarefa + o ajuste da frente. Tudo editável em <estado>/native/projetos.json
(o dono muda pelo Commander Web → Empresa Virtual; pedido "cotas").
"""
from __future__ import annotations

import json
import time
from pathlib import Path

FRENTES = {
    "dc-produto": {"empresa": "deck-commander", "nome": "Deck Commander — Produto", "repo": "C:/dev/dc-retomada"},
    "dc-ports": {"empresa": "deck-commander", "nome": "Deck Commander — Ports", "repo": "C:/dev/dc-retomada"},
    "dc-traducao": {"empresa": "deck-commander", "nome": "Deck Commander — Tradução", "repo": "C:/dev/dc-retomada"},
    "dc-remaster": {"empresa": "deck-commander", "nome": "Deck Commander — Remaster", "repo": "C:/dev/dc-retomada"},
    "gl-roblox": {"empresa": "gl-games", "nome": "GL Games — Roblox", "repo": "C:/dev/gl-game-factory"},
    "gl-uefn": {"empresa": "gl-games", "nome": "GL Games — Fortnite/UEFN", "repo": "C:/dev/gl-game-factory"},
}
EMPRESAS = {"deck-commander": "Deck Commander", "gl-games": "GL Games"}
PADRAO = {"cotas": {"deck-commander": 0.6, "gl-games": 0.4}, "ajuste_frente": {}, "janela_h": 6}


def _carregar_frentes_extras() -> None:
    """Projetos novos registrados pela governança global (gov.py projeto-novo) entram como frente/empresa extra.

    Arquivo: <estado>/native/frentes_extras.json. Sem o arquivo nada muda. Empresa nova começa com cota 0
    (usa só a sobra, nunca tira recurso do Deck Commander/GL Games) até o dono ajustar a cota.
    """
    import os
    arq = Path(os.environ.get("DC_RETOMADA_DIR", r"C:\dev\dc-consolida\work\retomada-local")) / "estado" / "native" / "frentes_extras.json"
    try:
        extras = json.loads(arq.read_text("utf-8"))
    except (OSError, ValueError):
        return
    for fid, f in (extras if isinstance(extras, dict) else {}).items():
        if fid in FRENTES or not isinstance(f, dict) or not f.get("empresa"):
            continue
        FRENTES[fid] = {"empresa": f["empresa"], "nome": f.get("nome", fid), "repo": f.get("repo", "")}
        EMPRESAS.setdefault(f["empresa"], f.get("empresa_nome", f["empresa"]))


_carregar_frentes_extras()
_PORTS = ("dc/ps4/", "dc/ps3/", "dc/ps3_", "dc/ps4_", "dc/native_engine", "native/", "tools/native/", "dc/native/backlog_p")


def config(state: Path) -> dict:
    try:
        c = json.loads((Path(state) / "native" / "projetos.json").read_text("utf-8"))
    except (OSError, ValueError):
        c = {}
    out = {**PADRAO, **{k: v for k, v in c.items() if k in PADRAO}}
    cotas = {e: float(out["cotas"].get(e, PADRAO["cotas"].get(e, 0.0))) for e in EMPRESAS}
    total = sum(max(0.0, v) for v in cotas.values()) or 1.0
    out["cotas"] = {e: max(0.0, v) / total for e, v in cotas.items()}
    return out


def salvar_config(state: Path, cotas: dict | None = None, ajuste_frente: dict | None = None) -> dict:
    atual = config(state)
    if cotas:
        for e, v in cotas.items():
            if e not in EMPRESAS or not 0 <= float(v) <= 1:
                raise ValueError(f"cota inválida: {e}={v}")
            atual["cotas"][e] = float(v)
    if ajuste_frente:
        for f, v in ajuste_frente.items():
            if f not in FRENTES or not -50 <= int(v) <= 50:
                raise ValueError(f"ajuste inválido: {f}={v}")
            atual["ajuste_frente"][f] = int(v)
    p = Path(state) / "native" / "projetos.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(atual, ensure_ascii=False, indent=1), "utf-8")
    return config(state)


def frente(tarefa: dict) -> str:
    f = tarefa.get("frente")
    if f in FRENTES:
        return f
    if str(tarefa.get("projeto", "")).startswith("gl"):
        return "gl-uefn" if "uefn" in str(tarefa.get("projeto")) or "fortnite" in str(tarefa.get("edicao", "")).lower() else "gl-roblox"
    saida = str((tarefa.get("orcamento") or {}).get("saida") or "")
    if saida.startswith("dc/traducao/"):
        return "dc-traducao"
    if "remaster" in saida or "texhd" in saida:
        return "dc-remaster"
    if saida.startswith(_PORTS):
        return "dc-ports"
    return "dc-produto"


def empresa(tarefa: dict) -> str:
    return FRENTES[frente(tarefa)]["empresa"]


def _uso_arq(state: Path) -> Path:
    return Path(state) / "native" / "uso.jsonl"


def uso(state: Path, agora: float | None = None, janela_h: float = 6) -> dict[str, int]:
    agora = agora or time.time()
    out = {e: 0 for e in EMPRESAS}
    try:
        for ln in _uso_arq(state).read_text("utf-8").splitlines()[-5000:]:
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if r.get("ts", 0) >= agora - janela_h * 3600 and r.get("empresa") in out:
                out[r["empresa"]] += 1
    except OSError:
        pass
    return out


def escolher(state: Path, candidatas: list[dict], agora: float | None = None) -> dict:
    """Próxima tarefa: empresa mais abaixo da cota (entre as que têm candidata) -> maior prioridade ajustada -> mais antiga."""
    cfg = config(state)
    por_emp: dict[str, list[dict]] = {}
    for t in candidatas:
        por_emp.setdefault(empresa(t), []).append(t)
    if len(por_emp) > 1:
        u = uso(state, agora, cfg["janela_h"])
        total = sum(u.values()) or 1
        # déficit = cota - fração usada; empate: a de maior cota
        emp = max(por_emp, key=lambda e: (cfg["cotas"].get(e, 0) - u.get(e, 0) / total, cfg["cotas"].get(e, 0)))
    else:
        emp = next(iter(por_emp))
    aj = cfg["ajuste_frente"]
    return min(por_emp[emp], key=lambda t: (-(t["prioridade"] + aj.get(frente(t), 0)), t["criado_em"]))


def registrar_uso(state: Path, tarefa: dict, worker: str, agora: float | None = None) -> None:
    p = _uso_arq(state)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": agora or time.time(), "empresa": empresa(tarefa), "frente": frente(tarefa),
                            "tarefa": tarefa["id"], "worker": worker}) + "\n")


def painel(base: Path, agora: float | None = None) -> dict:
    """Visão por empresa/frente para o Commander Web: fila, em execução, aprovadas, integradas, falhas, ociosidade."""
    from types import SimpleNamespace

    from dc.native import fila
    agora = agora or time.time()
    state = Path(base) / "estado"
    rows = fila.listar(SimpleNamespace(state=state))
    met = []
    try:
        for ln in (Path(base) / "metricas.jsonl").read_text("utf-8").splitlines()[-4000:]:
            try:
                m = json.loads(ln)
            except ValueError:
                continue
            if m.get("tipo") == "ia_local" and m.get("ts", 0) >= agora - 86400:
                met.append(m)
    except OSError:
        pass
    por_tarefa = {t["id"]: t for t in rows}
    publicadas = set()
    try:
        import subprocess
        log = subprocess.run(["git", "log", "--since=24 hours ago", "--format=%s"], cwd=FRENTES["dc-produto"]["repo"],
                             capture_output=True, text=True, timeout=20).stdout
        publicadas = {ln.split(" ")[1] for ln in log.splitlines() if ln.startswith("Publica ")}
    except (OSError, subprocess.SubprocessError, IndexError):
        pass
    cfg = config(state)
    u = uso(state, agora, cfg["janela_h"])
    out = {"cotas": cfg["cotas"], "uso_reservas": u, "empresas": {}}
    for e, nome in EMPRESAS.items():
        frentes = {}
        for f, d in FRENTES.items():
            if d["empresa"] != e:
                continue
            ts = [t for t in rows if frente(t) == f]
            ms = [m for m in met if m.get("tarefa") in por_tarefa and frente(por_tarefa[m["tarefa"]]) == f]
            frentes[f] = {
                "nome": d["nome"],
                "fila": sum(t["estado"] == fila.PENDENTE for t in ts),
                "executando": [{"etapa": t.get("etapa"), "ia": (t.get("orcamento") or {}).get("modelo") or t.get("recurso_preferido"),
                                "desde_min": round((agora - float(t.get("atualizado_em") or agora)) / 60)}
                               for t in ts if t["estado"] == fila.EM_EXECUCAO],
                "aprovadas_24h": sum(1 for m in ms if m.get("passou")),
                "reprovadas_24h": sum(1 for m in ms if not m.get("passou")),
                "horas_ia_24h": round(sum(m.get("inferencia_s") or 0 for m in ms) / 3600, 2),
                "integradas_24h": sum(1 for t in ts if t.get("etapa") in publicadas),
                "falhas": [{"etapa": t.get("etapa"), "erro": (t.get("erro") or "")[-160:]} for t in ts if t["estado"] == fila.FALHOU][-5:],
            }
        ativo = any(fr["executando"] for fr in frentes.values())
        pronto = any(fr["fila"] for fr in frentes.values())
        out["empresas"][e] = {"nome": nome, "cota": cfg["cotas"][e], "frentes": frentes,
                              "situacao": "trabalhando" if ativo else "com fila, aguardando recurso" if pronto else "ocioso (sem tarefa pronta)"}
    return out
