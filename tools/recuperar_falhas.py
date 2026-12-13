"""Recupera tarefas ia_codigo que esgotaram tentativas (chamado pelo supervisor a cada ciclo).

Para cada etapa-base cuja rodada mais recente FALHOU e nenhuma outra rodada está viva ou concluída,
cria a próxima refação `<base>-rN` herdando o último erro e o último código (cópia em
<base>/herancas/), trocando de modelo:
    o modelo de cada refação é escolhido por dc.native.roteador (aprovações medidas por hora de inferência)
Depois de r4 a etapa fica em `<base>/revisao_oraculo.json` para o próximo pedido ao ChatGPT
(spec/oráculo possivelmente ambíguos), sem gerar mais tentativas.

Escalonamento por evidência (13/12, pedido do dono: não gastar 12 tentativas na mesma abordagem):
- a causa de cada falha é classificada (infraestrutura, privacidade, interface, asserção, sintaxe...);
  infraestrutura e privacidade não gastam rodada, e privacidade tira a nuvem da próxima rota;
- a MESMA falha (mesmo teste, mesma exceção) em 3 rodadas seguidas, com 2 ou mais modelos, encerra as
  refações: a abordagem está esgotada e a etapa vai para a revisão (replanejamento; depois IA paga,
  ver tools/escalar_pago.py, só com crédito oficial disponível);
- refação tem 2 tentativas por modelo (eram 4: o mesmo modelo repetia o mesmo erro);
- etapa cuja última refação o vigia cancelou por repetição improdutiva não fica órfã: vai à revisão.

Recuperação de paradas (`retomar_paradas`): tarefa PAUSADA há mais de PARADA_S sem drenagem em curso e
sem dependência pendente volta para a fila; tarefa pendente para um slot que não existe é reatribuída.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

BASE = Path(os.environ.get("DC_RETOMADA_DIR", r"C:\dev\dc-consolida\work\retomada-local"))
REPO = Path(__file__).resolve().parents[1]
ROTACAO = {2: ("nuvem", "nuvem:auto"), 3: ("ollama", "ollama:qwen3-coder:30b"), 4: ("ps4", "ps4-27b")}  # nuvem grátis no 1º reparo (11/12)
MAX_RODADA = 4
MAX_TOTAL = 8  # rodadas perdidas por infraestrutura não contam, mas há um teto para não virar laço
TENTATIVAS_REFACAO = 2
MESMA_FALHA_RODADAS = 3
PARADA_S = 6 * 3600
INFRA = ("Erro ao ler arquivos", "PermissionError", "nenhum provedor gratuito", "arquivos do oráculo ausentes",
         "HTTP 429", "resposta vazia", "lease")


def _infra(erro: str) -> bool:
    """Falha que não diz nada sobre o código (slot atrás, privacidade, cota/rede): não gasta rodada do modelo."""
    e = erro or ""
    return "Oráculo falhou" not in e and "Erro no oráculo" not in e and any(k in e for k in INFRA)


def causa(erro: str) -> str:
    e = erro or ""
    if "dado pessoal" in e or "caminho local" in e:
        return "privacidade"
    if _infra(e):
        return "infraestrutura"
    if "SyntaxError" in e or "IndentationError" in e:
        return "sintaxe"
    if re.search(r"ImportError|ModuleNotFoundError|cannot import name|has no attribute", e):
        return "interface"
    if "Timeout" in e or "timed out" in e:
        return "tempo"
    if "AssertionError" in e or "DID NOT RAISE" in e or "assert " in e:
        return "assercao"
    return "outro"


def assinatura(erro: str) -> str:
    """Mesma falha = mesmos testes reprovados com o mesmo tipo de exceção (o texto varia entre modelos)."""
    achados = re.findall(r"(?:FAILED|ERROR) (\S+?)(?: - (\w+))?(?:[:\s]|$)", erro or "")
    if achados:
        return "|".join(sorted({f"{t}:{x}" for t, x in achados}))
    return causa(erro) + ":" + re.sub(r"\d+", "#", (erro or "").strip().splitlines()[-1] if (erro or "").strip() else "")[:120]


def abordagem_esgotada(lista: list[tuple[int, dict]]) -> str | None:
    """Motivo, se as últimas rodadas efetivas repetem a mesma falha com modelos diferentes."""
    efetivas = [t for _, t in sorted(lista, key=lambda x: x[0])
                if t["estado"] == "FALHOU" and causa(t.get("erro") or "") not in ("infraestrutura", "privacidade")]
    ult = efetivas[-MESMA_FALHA_RODADAS:]
    if len(ult) < MESMA_FALHA_RODADAS:
        return None
    assin = {assinatura(t.get("erro") or "") for t in ult}
    modelos = {(t.get("orcamento") or {}).get("modelo") for t in ult}
    if len(assin) == 1 and len(modelos) >= 2:
        return f"mesma falha em {len(ult)} rodadas com {len(modelos)} modelos: {next(iter(assin))[:200]}"
    return None


def _base(etapa: str) -> tuple[str, int]:
    m = re.match(r"^(.*)-r(\d+)$", etapa)
    return (m.group(1), int(m.group(2))) if m else (etapa, 1)


def _rota(base: Path, slots: dict, tarefas: list[dict], etapa: str, modelo_falhou: str | None,
          evitar: set | None = None):
    """Reparo vai para o braço de maior aprovação/hora medida (dc.native.roteador); slot com falhas de
    infraestrutura recentes (cota, rede, gateway; não reprovação no oráculo) fica de fora por 1 h."""
    import time
    from dc.native import roteador
    agora = time.time()
    ruins = set()
    for slot in slots:
        ult = [t for t in tarefas if t.get("recurso_preferido") == slot and t["estado"] == "FALHOU"
               and agora - float(t.get("atualizado_em") or 0) < 3600][-3:]
        if len(ult) == 3 and all("oráculo" not in (t.get("erro") or "") for t in ult):
            ruins.add(slot)
    todos = [s for s in (slots or roteador.PADRAO) if s in roteador.bracos(base)]
    livres = [s for s in todos if s not in ruins and s not in (evitar or set())] or \
        [s for s in todos if s not in (evitar or set())] or todos
    return roteador.escolher(base, livres, etapa, excluir_modelo=modelo_falhou)


def recuperar(base: Path, slots: dict[str, Path], fila) -> dict:
    paths = SimpleNamespace(state=base / "estado")
    tarefas = fila.listar(paths)
    grupos: dict[str, list] = {}
    for t in tarefas:
        if (t.get("orcamento") or {}).get("tipo") != "ia_codigo":
            continue
        b, n = _base(t["etapa"])
        grupos.setdefault(b, []).append((n, t))
    rel = {"criadas": [], "revisao": []}
    revisao_p = base / "revisao_oraculo.json"
    revisao = json.loads(revisao_p.read_text(encoding="utf-8")) if revisao_p.exists() else {}
    substituidas = {v for t in tarefas if t["estado"] != "FALHOU"
                    for v in ((t.get("orcamento") or {}).get("substitui") or [])}
    for b, lista in grupos.items():
        if any(t["estado"] not in ("FALHOU", "CANCELADA") for _, t in lista) or b in substituidas:
            continue  # viva/concluída, ou já há rota substituta em andamento
        if not any(t["estado"] == "FALHOU" for _, t in lista):
            continue  # só canceladas: decisão de quem cancelou (pacote dispensado, dono)
        n, ult = max(lista, key=lambda x: x[0])
        if ult["estado"] == "CANCELADA":
            # o vigia cancelou a refação por repetição improdutiva: antes ficava órfã para sempre
            # (situacao() = aguardando_recuperacao, fila vazia, planejador sem trabalho)
            if b not in revisao:
                falhou = max((x for x in lista if x[1]["estado"] == "FALHOU"), key=lambda x: x[0])[1]
                revisao[b] = {"rodadas": n, "erro": (falhou.get("erro") or "")[-3000:], "motivo": "cancelada por repetição improdutiva",
                              "causa": causa(falhou.get("erro") or ""), "oraculo": falhou["orcamento"]["oraculo"],
                              "saida": falhou["orcamento"]["saida"]}
                rel["revisao"].append(b)
            continue
        esgotada = abordagem_esgotada(lista)
        if esgotada and b not in revisao:
            revisao[b] = {"rodadas": n, "erro": (ult.get("erro") or "")[-3000:], "motivo": esgotada,
                          "causa": causa(ult.get("erro") or ""), "oraculo": ult["orcamento"]["oraculo"],
                          "saida": ult["orcamento"]["saida"]}
            rel["revisao"].append(b)
            continue
        efetivas = n - sum(1 for _, t in lista if _infra(t.get("erro") or ""))
        if b in revisao and _infra(revisao[b].get("erro") or "") and n < MAX_TOTAL:
            revisao.pop(b)  # foi parar na revisão só por infraestrutura: volta para os modelos
            rel.setdefault("reabertas", []).append(b)
        if b in revisao and n < MAX_RODADA:
            continue  # já encaminhada à revisão do oráculo (sem modelo com chance medida)
        if n >= MAX_RODADA and (efetivas >= MAX_RODADA or n >= MAX_TOTAL):
            if b not in revisao:
                revisao[b] = {"rodadas": n, "erro": (ult.get("erro") or "")[-3000:],
                              "oraculo": ult["orcamento"]["oraculo"], "saida": ult["orcamento"]["saida"]}
                rel["revisao"].append(b)
            continue
        prox = n + 1
        evitar = {"nuvem"} if causa(ult.get("erro") or "") == "privacidade" else set()
        escolha = _rota(base, slots, tarefas, f"{b}-r{prox}", (ult.get("orcamento") or {}).get("modelo"), evitar)
        if escolha is None:  # nenhum modelo tem chance medida de consertar: vai direto à revisão do oráculo
            if b not in revisao:
                revisao[b] = {"rodadas": n, "erro": (ult.get("erro") or "")[-3000:], "motivo": "sem modelo com chance medida",
                              "oraculo": ult["orcamento"]["oraculo"], "saida": ult["orcamento"]["saida"]}
                rel["revisao"].append(b)
            continue
        recurso, modelo = escolha
        orc = dict(ult["orcamento"])
        orc["modelo"] = modelo
        orc["herda_erro"] = ult.get("erro") or ""
        orc["causa_anterior"] = causa(ult.get("erro") or "")
        orc.pop("herda_codigo", None)
        origem = Path(slots.get(ult.get("recurso_preferido") or "", "")) / orc["saida"]
        if origem.is_file():
            destino = base / "herancas" / f"{b}-r{prox}.py"
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(origem, destino)
            orc["herda_codigo"] = str(destino)
        novo = fila.pedir(paths, ult["projeto"], ult["edicao"], f"{b}-r{prox}", prioridade=ult.get("prioridade", 0) + 1,
                          max_tentativas=TENTATIVAS_REFACAO, recurso_preferido=recurso, orcamento=orc)
        rel["criadas"].append(novo["etapa"])
    if rel["revisao"] or rel.get("reabertas"):
        revisao_p.write_text(json.dumps(revisao, ensure_ascii=False, indent=1), encoding="utf-8")
    return rel


def retomar_paradas(base: Path, slots: dict, fila, agora: float | None = None) -> dict:
    """Tarefas que ninguém vai mover: PAUSADA há mais de PARADA_S sem drenagem em curso e sem dependência
    pendente (achado 13/12: 4 tarefas pausadas desde 07/12), e PENDENTE para slot inexistente."""
    import time
    agora = time.time() if agora is None else agora
    paths = SimpleNamespace(state=base / "estado")
    rel = {"retomadas": [], "reatribuidas": [], "dependencia_morta": []}
    if (base / "drenagem.json").exists():
        return rel  # drenagem em curso retoma as suas ao terminar
    tarefas = fila.listar(paths)
    por_base: dict[str, list[dict]] = {}
    for t in tarefas:
        por_base.setdefault(_base(t["etapa"])[0], []).append(t)

    def dep_ok(d: str) -> bool | None:  # True concluída, False morta, None ainda em andamento
        ts = por_base.get(_base(d)[0], [])
        if any(x["estado"] == "CONCLUIDA" for x in ts):
            return True
        if ts and all(x["estado"] in ("FALHOU", "CANCELADA") for x in ts):
            return False
        return None

    for t in tarefas:
        if t["estado"] == "PAUSADA" and agora - float(t.get("atualizado_em") or 0) > PARADA_S:
            deps = [dep_ok(d) for d in ((t.get("orcamento") or {}).get("depende") or [])]
            if all(d is True for d in deps):
                try:
                    fila.retomar(paths, t["id"])
                    rel["retomadas"].append(t["etapa"])
                except ValueError:
                    pass
            elif any(d is False for d in deps):
                rel["dependencia_morta"].append(t["etapa"])
        elif t["estado"] == "PENDENTE" and slots and t.get("recurso_preferido") and t["recurso_preferido"] not in slots \
                and (t.get("orcamento") or {}).get("tipo") == "ia_codigo":
            novo = _rota(base, slots, tarefas, t["etapa"], None)
            if novo:
                def mover(lista, tid=t["id"], rec=novo[0], mod=novo[1]):
                    for x in lista:
                        if x["id"] == tid and x["estado"] == "PENDENTE":
                            x["recurso_preferido"] = rec
                            x.setdefault("orcamento", {})["modelo"] = mod
                fila.atualizar(paths, mover)
                rel["reatribuidas"].append(t["etapa"])
    return rel


def main_silencioso() -> dict:
    sys.path.insert(0, str(REPO))
    from dc.native import fila
    slots = json.loads((BASE / "slots.json").read_text(encoding="utf-8"))
    slots = {k: Path(v) for k, v in slots.items()}
    rel = recuperar(BASE, slots, fila)
    paradas = retomar_paradas(BASE, slots, fila)
    if any(paradas.values()):
        rel["paradas"] = paradas
    return rel


if __name__ == "__main__":
    print(json.dumps(main_silencioso(), ensure_ascii=False))
