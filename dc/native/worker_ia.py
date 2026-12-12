from __future__ import annotations
from types import SimpleNamespace

import json
import os
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dc.native import fila
from dc.native import ia_tarefa
from dc.native.trava_unica import TravaUnica


def _diretriz_local() -> str:
    """Política persistente anexada aos prompts, sem depender do Codex."""
    configured = os.environ.get(
        "DC_LOCAL_DIRECTIVE",
        str(Path(__file__).resolve().parents[2] / "docs" / "DIRETRIZ_OPERACAO.md"),
    )
    try:
        text = Path(configured).read_text(encoding="utf-8")
    except OSError:
        return ""
    # Política é contexto de segurança, não substitui a especificação/oráculo.
    return text[:12000]


@dataclass
class Config:
    base: Path
    slots: dict[str, Path]

    def paths(self) -> SimpleNamespace:
        state = self.base / "estado"
        state.mkdir(parents=True, exist_ok=True)
        return SimpleNamespace(state=state)


def pausados(base: Path) -> set[str]:
    try:
        return set(json.loads((base / "pausados.json").read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        return set()


def _do_git(repo: Path, rel_p: str, destino: Path) -> bool:
    """Spec/oráculo commitados na branch principal mas ausentes no slot: copia de lá (só leitura do histórico)."""
    import subprocess
    for ref in ("retomada/executor-local", "HEAD"):
        r = subprocess.run(["git", "show", f"{ref}:{rel_p}"], cwd=repo, capture_output=True, timeout=30)
        if r.returncode == 0:
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(r.stdout)
            return True
    return False


LOCAIS = ("ps4-27b", "ollama:qwen2.5-coder:7b")  # Garlic (PS4) e depois a GPU do notebook: nada sai do PC


def _chamar_com_local(chamar, modelo: str, prompt: str, timeout):
    """Nuvem gratuita recusou por privacidade (prompt com caminho local) ou não respondeu (429/vazio):
    a mesma tarefa vai para um modelo LOCAL em vez de falhar. Nunca o contrário (local -> nuvem)."""
    try:
        return chamar(modelo, prompt, timeout=timeout)
    except (PermissionError, RuntimeError) as e:
        if not str(modelo).startswith("nuvem") or (isinstance(e, RuntimeError) and "gratuito" not in str(e)):
            raise
        ultimo = e
    for local in LOCAIS:
        try:
            r = chamar(local, prompt, timeout=timeout)
            r.setdefault("backend", local)
            r["redirecionado_de"] = modelo
            return r
        except Exception as e:  # noqa: BLE001 - tenta o próximo local
            ultimo = e
    raise ultimo


def rodada(cfg: Config, slot: str, *, chamar: callable, rodar: callable, timeout_s: int = 1800) -> dict | None:
    worker_id = f"worker_ia:{slot}"
    # Uma tarefa de IA tem duas fases potencialmente longas: inferência e
    # teste-oráculo. A lease anterior cobria apenas uma delas e expirava antes
    # de o executor poder publicar a falha/resultado. A margem abaixo só
    # protege a posse; o timeout individual continua sendo imposto ao modelo e
    # ao teste, e a fila recupera a tarefa se o processo realmente cair.
    if slot in pausados(cfg.base):  # pausado pelo dono no Commander Web
        return None
    try:  # capacidade compartilhada com o Codex: recurso reservado por outro agente não é usado
        from dc.native import coordenacao
        if not coordenacao.livre_para(cfg.base, "claude-worker", slot):
            return None
    except Exception:  # noqa: BLE001 - coordenação ilegível não pode parar o worker
        pass
    tarefa = fila.reservar(cfg.paths(), worker_id, lease_segundos=max(timeout_s * 3, 7200), recursos={slot})
    if tarefa is None:
        return None

    repo = cfg.slots[slot]
    orc = tarefa["orcamento"]
    if orc.get("repo"):  # tarefa de outro projeto (GL Games): só repositórios registrados em projetos.FRENTES
        from dc.native import projetos
        if Path(orc["repo"]).resolve() not in {Path(d["repo"]).resolve() for d in projetos.FRENTES.values()}:
            fila.falhar(cfg.paths(), tarefa["id"], worker_id, f"repositório não registrado: {orc['repo']}")
            return {"estado": "falhou", "tarefa": tarefa["id"], "slot": slot}
        repo = Path(orc["repo"])
    tarefa_id = tarefa["id"]

    if orc["tipo"] == "ia_codigo":
        spec_path = (repo / orc["spec"]).resolve()
        oraculo_path = (repo / orc["oraculo"]).resolve()
        saida_rel = orc["saida"]
        saida_abs = (repo / saida_rel).resolve()

        try:
            saida_abs.relative_to(Path(repo).resolve())
        except ValueError:
            fila.falhar(cfg.paths(), tarefa_id, worker_id, f"Saída {saida_rel} não está dentro do repositório {repo}")
            return {"estado": "falhou", "tarefa": tarefa_id, "slot": slot}

        if saida_abs == oraculo_path:
            fila.falhar(cfg.paths(), tarefa_id, worker_id, "Saída não pode ser o oráculo")
            return {"estado": "falhou", "tarefa": tarefa_id, "slot": slot}

        for rel_p, abs_p in ((orc["spec"], spec_path), (orc["oraculo"], oraculo_path)):
            if not abs_p.is_file():  # slot atrás do commit da delegação: os worktrees compartilham o histórico
                _do_git(repo, rel_p, abs_p)
        try:
            spec_txt = spec_path.read_text(encoding="utf-8")
            oraculo_txt = oraculo_path.read_text(encoding="utf-8")
            contexto = {}
            for caminho in orc.get("contexto", []):  # lista de caminhos relativos ao repo
                contexto[caminho] = (repo / caminho).read_text(encoding="utf-8")
        except Exception as e:
            fila.falhar(cfg.paths(), tarefa_id, worker_id, f"Erro ao ler arquivos: {e}")
            return {"estado": "falhou", "tarefa": tarefa_id, "slot": slot}

        anterior = None
        erro = tarefa.get("erro")
        fonte = saida_abs if erro else None
        if not erro and orc.get("herda_erro"):  # refação -rN: continua de onde a rodada anterior parou
            erro = orc["herda_erro"]
            fonte = Path(orc["herda_codigo"]) if orc.get("herda_codigo") else None
        if fonte is not None and fonte.is_file():  # retry: o modelo corrige em vez de recomeçar
            try:
                anterior = fonte.read_text(encoding="utf-8", errors="replace")
            except OSError:
                anterior = None
        prompt = ia_tarefa.montar_prompt(spec_txt, contexto, oraculo_txt, erro, codigo_anterior=anterior)
        diretriz = _diretriz_local()
        if diretriz:
            prompt = "DIRETRIZ LOCAL VINCULANTE:\n" + diretriz + "\n\n" + prompt

        try:
            r = _chamar_com_local(chamar, orc["modelo"], prompt, orc.get("timeout_s", timeout_s))
        except Exception as e:
            fila.falhar(cfg.paths(), tarefa_id, worker_id, f"{type(e).__name__}: {e}")
            return {"estado": "falhou", "tarefa": tarefa_id, "slot": slot}

        codigo = ia_tarefa.extrair_codigo(r["texto"])
        saida_final = saida_abs
        saida_final.parent.mkdir(parents=True, exist_ok=True)
        saida_final.write_text(codigo, encoding="utf-8", newline="\n")

        try:
            if rodar is subprocess.run:
                if os.name != "nt":
                    raise RuntimeError('executor isolado WSL indisponível; execução recusada')
                from dc.native.oraculo_isolado import executar
                resultado = executar(repo, orc["oraculo"], orc.get("timeout_s", timeout_s), pacote=orc.get("pacote", "dc"))
            else:
                resultado = rodar([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", orc["oraculo"]],
                                  cwd=str(repo), capture_output=True, text=True, timeout=orc.get("timeout_s", timeout_s))
            if resultado.returncode != 0:
                raise RuntimeError(f"Oráculo falhou: {resultado.stderr or resultado.stdout}")
        except Exception as e:
            aviso = ""
            if r.get("cortada"):
                aviso = ("A RESPOSTA ANTERIOR FOI CORTADA POR TAMANHO. Responda só com UM bloco ```python "
                         "com o módulo completo, sem explicações e com poucos comentários.\n")
            fila.falhar(cfg.paths(), tarefa_id, worker_id, f"{aviso}Erro no oráculo: {e}")
            _gravar_metrica(cfg.base, {
                "ts": time.time(), "tipo": "ia_local", "equipamento": slot, "modelo": orc.get("modelo"),
                "backend": r.get("backend"), "tarefa": tarefa_id, "etapa": tarefa.get("etapa"),
                "passou": False, "cortada": bool(r.get("cortada")), "duracao_s": r.get("segundos", 0),
                "inferencia_s": r.get("segundos", 0), "tokens_saida": r.get("tokens_saida", 0),
                "teste": "pytest " + orc["oraculo"]})
            return {"estado": "falhou", "tarefa": tarefa_id, "slot": slot}

        aprovado = cfg.base / "aprovados" / tarefa_id / saida_rel
        aprovado.parent.mkdir(parents=True, exist_ok=True)
        aprovado.write_text(codigo, encoding="utf-8")
        fila.concluir(cfg.paths(), tarefa_id, worker_id)

        duracao = r.get("segundos", 0)
        tokens = r.get("tokens_saida", 0)
        backend = r.get("backend", "desconhecido")
        etapa = tarefa.get("etapa", "ia_local")
        metrica = {
            "ts": time.time(),
            "tipo": "ia_local",
            "equipamento": slot,
            "modelo": orc.get("modelo"),
            "backend": backend,
            "tarefa": tarefa_id,
            "etapa": etapa,
            "passou": True,
            "duracao_s": duracao,
            "inferencia_s": duracao,
            "tokens_saida": tokens,
            "teste": "pytest " + orc["oraculo"]
        }
        _gravar_metrica(cfg.base, metrica)

    elif orc["tipo"] == "deterministico":
        if tarefa.get('projeto') == 'operacao-autonoma':
            fila.falhar(cfg.paths(), tarefa_id, worker_id, 'runner determinístico não autorizado para candidatos autônomos sem sandbox')
            return {'estado': 'falhou', 'tarefa': tarefa_id, 'slot': slot}
        argv = orc["argv"]
        if not (argv[0] in ("python", "python3", sys.executable) and
                ((argv[1] == "-m" and argv[2].startswith(("dc.", "tools."))) or
                 (argv[1].startswith("tools/")))):
            fila.falhar(cfg.paths(), tarefa_id, worker_id, "Comando não permitido")
            return {"estado": "falhou", "tarefa": tarefa_id, "slot": slot}

        inicio = time.monotonic()
        try:
            resultado = rodar([sys.executable] + argv[1:], cwd=str(repo), capture_output=True, text=True,
                              timeout=orc.get("timeout_s", timeout_s))
            if resultado.returncode != 0:
                raise RuntimeError(f"Comando falhou: {resultado.stderr or resultado.stdout}")
        except Exception as e:
            fila.falhar(cfg.paths(), tarefa_id, worker_id, f"Erro ao executar comando: {e}")
            return {"estado": "falhou", "tarefa": tarefa_id, "slot": slot}

        fila.concluir(cfg.paths(), tarefa_id, worker_id)

        duracao = time.monotonic() - inicio
        metrica = {
            "ts": time.time(),
            "tipo": "deterministico",
            "equipamento": slot,
            "modelo": None,
            "backend": None,
            "tarefa": tarefa_id,
            "etapa": tarefa.get("etapa", "deterministico"),
            "passou": True,
            "duracao_s": duracao,
            "inferencia_s": None,
            "tokens_saida": None,
            "teste": " ".join(argv)
        }
        _gravar_metrica(cfg.base, metrica)

    return {"estado": "concluida", "tarefa": tarefa_id, "slot": slot}


def _gravar_metrica(base: Path, metrica: dict) -> None:
    arquivo = base / "metricas.jsonl"
    with open(arquivo, "a", encoding="utf-8") as f:
        f.write(json.dumps(metrica) + "\n")


def resumo_metricas(base: Path) -> dict:
    arquivo = base / "metricas.jsonl"
    if not arquivo.exists():
        return {"por_tipo": {}, "por_equipamento": {}}

    dados = []
    with open(arquivo, "r", encoding="utf-8") as f:
        for linha in f:
            try:
                dados.append(json.loads(linha.strip()))
            except json.JSONDecodeError:
                continue

    por_tipo = {}
    por_equipamento = {}

    for d in dados:
        tipo = d.get("tipo", "desconhecido")
        equip = d.get("equipamento", "desconhecido")
        passou = d.get("passou", False)
        duracao = d.get("duracao_s", 0)

        if tipo not in por_tipo:
            por_tipo[tipo] = {"total": 0, "passou": 0, "duracao_s": 0}
        if equip not in por_equipamento:
            por_equipamento[equip] = {"total": 0, "passou": 0, "duracao_s": 0}

        por_tipo[tipo]["total"] += 1
        por_tipo[tipo]["duracao_s"] += duracao
        if passou:
            por_tipo[tipo]["passou"] += 1

        por_equipamento[equip]["total"] += 1
        por_equipamento[equip]["duracao_s"] += duracao
        if passou:
            por_equipamento[equip]["passou"] += 1

    return {"por_tipo": por_tipo, "por_equipamento": por_equipamento}


def loop(cfg: Config, *, parar: threading.Event | None = None, chamar: callable, rodar: callable, intervalo: float = 20) -> int:
    if parar and parar.is_set():
        return 0
    parar = parar or threading.Event()

    lock_path = cfg.base / "worker_ia.lock"
    with TravaUnica(lock_path) as ok:
        if not ok:
            return 2

        def iniciar(slot):
            t = threading.Thread(target=_rodar_slot, args=(cfg, slot, chamar, rodar, parar, intervalo),
                                 daemon=True, name=f"slot-{slot}")
            t.start()
            return t

        threads = {slot: iniciar(slot) for slot in cfg.slots}
        ultimo_status = 0.0
        # vigia: um slot cuja thread morreu é relançado (o processo vivo escondia slots parados)
        while not parar.is_set():
            if time.monotonic() - ultimo_status >= 300:
                try:
                    from dc.native import produtividade_local
                    produtividade_local.atualizar(cfg.base, cfg.slots)
                except Exception as e:
                    print(f"[produtividade] erro: {e!r}", file=sys.stderr, flush=True)
                ultimo_status = time.monotonic()
            try:
                from dc.native import planejador_local
                criadas = planejador_local.ciclo(cfg.base, cfg.slots)
                if criadas:
                    print(f"[planejador] criadas: {criadas}", flush=True)
            except Exception as e:
                print(f"[planejador] erro: {e!r}", file=sys.stderr, flush=True)
            try:
                # backlog fixo esgotado não pode mais parar a operação: objetivos -> modelos locais -> tarefas
                from dc.native import planejador_aberto
                planejador_aberto.ciclo(cfg.base, cfg.slots)
            except Exception as e:
                print(f"[planejador-aberto] erro: {e!r}", file=sys.stderr, flush=True)
            for nome in ("vigia", "ci", "remaster_fabrica", "status_deck"):  # CI no Deck, Commander Remaster, /fabrica
                try:
                    mod = __import__(f"dc.native.{nome}", fromlist=["ciclo"])
                    if nome == "status_deck":
                        threading.Thread(target=mod.ciclo, args=(cfg.base,), daemon=True).start()
                    else:
                        mod.ciclo(cfg.base)
                except Exception as e:  # noqa: BLE001 - auxiliares nunca derrubam o worker
                    print(f"[{nome}] erro: {e!r}", file=sys.stderr, flush=True)
            for slot, t in list(threads.items()):
                if not t.is_alive() and not parar.is_set():
                    print(f"[worker] slot {slot} parado; relançando", file=sys.stderr, flush=True)
                    threads[slot] = iniciar(slot)
            if parar.wait(max(intervalo, 1)):
                break
        for t in threads.values():
            t.join(timeout=5)

        return 0


def _rodar_slot(cfg: Config, slot: str, chamar: callable, rodar: callable, parar: threading.Event, intervalo: float = 30.0):
    while not parar.is_set():
        try:
            r = rodada(cfg, slot, chamar=chamar, rodar=rodar)
        except Exception as e:  # ex.: lease perdida durante inferência longa; o slot não pode morrer
            import traceback
            print(f"[worker] slot {slot}: {e!r}", file=sys.stderr, flush=True)
            traceback.print_exc()
            if parar.wait(intervalo):
                break
            continue
        if r is None:
            if parar.wait(intervalo):
                break
        else:
            if not fila.listar(cfg.paths()):
                if parar.wait(intervalo):
                    break


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description="Worker IA persistente")
    parser.add_argument("--loop", action="store_true", help="Rodar em loop")
    parser.add_argument("--uma", action="store_true", help="Rodar uma vez por slot e sair")
    parser.add_argument("--metricas", action="store_true", help="Imprimir resumo de métricas")
    args = parser.parse_args(argv)

    base = Path(os.environ.get("DC_RETOMADA_DIR", r"C:\dev\dc-consolida\work\retomada-local"))
    slots_path = base / "slots.json"

    if not slots_path.exists():
        repo_path = Path(__file__).resolve().parents[2]
        slots_path = repo_path / "slots.json"
        if not slots_path.exists():
            print("Nenhum arquivo slots.json encontrado.")
            return 1

    with open(slots_path, "r", encoding="utf-8") as f:
        slots_dict = json.load(f)

    cfg = Config(base=base, slots={k: Path(v) for k, v in slots_dict.items()})

    if args.metricas:
        print(json.dumps(resumo_metricas(cfg.base), indent=2))
        return 0

    if args.uma:
        for slot in cfg.slots:
            r = rodada(cfg, slot, chamar=ia_tarefa.chamar, rodar=subprocess.run)
            if r is None:
                print(f"Nenhuma tarefa para {slot}")
        return 0

    if args.loop:
        return loop(cfg, chamar=ia_tarefa.chamar, rodar=subprocess.run)

    print("Uso: --loop | --uma | --metricas")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
