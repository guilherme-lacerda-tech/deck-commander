"""Entrega de um jogo ao aparelho escolhido na confirmação (Steam Deck, PC, RG505, celular).

Uma operação `entrega_destino` por (destino, aparelho, conteúdo) na mesma Operation Store dos downloads:
persistente, retomada sozinha e deduplicada. O jogo é identificado EXATAMENTE pelo arquivo publicado no Deck e pelo
SHA-256 do catálogo (nunca por título parecido). Os transportes são os que já existem:
- RG505: fila do agente no PC (universal: <rg505>-fila.json); só conclui quando o agente devolve "feito";
- PC: fila de transferências (transferir.enfileirar); só conclui quando o PC devolve "pronto" (o agente confere
  cada arquivo);
- celular: o app pareado busca as entregas DELE (/v1/entregas), baixa do Deck (/v1/arquivo) e confirma com o
  SHA-256 do arquivo gravado (/v1/entregas/confirmar); outro aparelho não vê nem confirma.
Aparelho desligado = a entrega fica pendente e anda quando ele voltar. Esperar não gasta tentativa.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

TYPE = "entrega_destino"
DESTINOS = ("deck", "pc", "rg505", "celular")
ESPERAS = ("waiting_source", "waiting_library", "waiting_device")
MAX_FALHAS = 4


def _res(op) -> dict:
    r = op.result
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except ValueError:
            r = None
    return r if isinstance(r, dict) else {}


def _sha(p: Path) -> str:
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def pedir(paths, store, *, destino, titulo, console, sha256, size, rom=None, origem_op=None, aparelho=None,
          catalogo_id=None) -> str | None:
    """Cria (ou devolve a já existente) entrega. Deck não precisa: o download já instala nele."""
    if destino not in DESTINOS:
        raise ValueError("destino desconhecido")
    if destino == "deck":
        return None
    if destino == "celular" and not aparelho:
        raise ValueError("escolha qual celular")
    if rom is None and origem_op is None:
        raise ValueError("entrega sem origem")
    from .lock import OperationLock
    with OperationLock(Path(paths.state) / "entregas-destino.lock", "entrega", TYPE, timeout=10):
        for r in store.conn.execute("SELECT id, params FROM operations WHERE type=? AND state IN "
                                    "('pending','running')", (TYPE,)):
            p = json.loads(r["params"])
            if (p["destino"], p.get("aparelho"), p["sha256"]) == (destino, aparelho, sha256):
                return r["id"]  # mesmo conteúdo já indo para o mesmo aparelho
        return store.enqueue(TYPE, {"destino": destino, "aparelho": aparelho, "titulo": titulo, "console": console,
                                    "sha256": sha256, "size": size, "rom": str(rom) if rom else None,
                                    "origem_op": origem_op, "catalogo_id": catalogo_id})


def _defer(store, op_id, result):
    espera = result.get("phase") in ESPERAS
    with store.tx(critical=True) as db:
        db.execute("UPDATE operations SET state='pending',result=?,finished_at=?,"
                   "attempts=CASE WHEN ? AND attempts>0 THEN attempts-1 ELSE attempts END "
                   "WHERE id=? AND state='running'",
                   (json.dumps(result), datetime.now(timezone.utc).isoformat(), int(espera), op_id))


def _rom(store, p) -> tuple[Path | None, dict | None]:
    """Arquivo de origem no Deck: o informado ou o publicado pelo download de origem."""
    if p.get("rom"):
        return Path(p["rom"]), None
    o = store.get(p["origem_op"])
    if o is None or o.state in ("failed", "cancelled"):
        return None, {"falha": "o download de origem não foi concluído"}
    files = _res(o).get("files") or []
    if o.state != "done" or not files:
        return None, {"phase": "waiting_source", "message": "Aguardando o download terminar no Deck."}
    return Path(files[0]), None


def _mesmo(a, b) -> bool:
    try:
        return bool(a) and bool(b) and Path(a).resolve() == Path(b).resolve()
    except OSError:
        return False


def _na_biblioteca(paths, rom: Path):
    from . import universal as U
    return next((x for x in U.biblioteca(paths) if _mesmo(x["aparelhos"].get("deck"), rom)), None)


def _rg505(paths, x, anterior: dict) -> dict:
    """Pedido EXATO na fila existente do RG505 (universal.pedir_item, atômico); acompanha só o id que guardou."""
    from . import universal as U
    falhas = int(anterior.get("falhas", 0))
    job = U.pedido(paths, "rg505", anterior["job"]) if anterior.get("job") else None
    if job and job["estado"] == "feito":
        return {"ok": True, "message": f"{x['titulo']} instalado no RG505 (confirmado pelo agente).", "job": job["id"]}
    if job and job["estado"] in ("pendente", "copiando"):
        return {"phase": "waiting_device", "message": "Na fila do RG505: copia quando ele estiver ligado.",
                "job": job["id"], "falhas": falhas}
    if job and job["estado"] == "erro":
        falhas += 1
        if falhas >= MAX_FALHAS:
            return {"falha": "RG505: " + (job.get("msg") or "falhou")}
    r = U.pedir_item(paths, "rg505", x)
    if r["situacao"] == "instalado":
        return {"ok": True, "message": f"{x['titulo']} já está no RG505.", "job": None}
    return {"phase": "waiting_device", "message": "Na fila do RG505: copia quando ele estiver ligado.",
            "job": r["id"], "falhas": falhas}


PC_DESTINO_PADRAO = {"fonte": "jogos_pc", "caminho": "Deck Commander"}


def _pc_destino(paths) -> dict:
    """Pasta do PC que recebe as entregas (commander-web.json -> "entregas_pc"); padrão: subpasta própria dentro da
    pasta autorizada do agente, para não misturar com a organização pessoal do dono."""
    from .arquivo_json import ler
    d = ler(Path(paths.config) / "commander-web.json", {}).get("entregas_pc") or {}
    return {"dispositivo": "pc", "fonte": str(d.get("fonte") or PC_DESTINO_PADRAO["fonte"]),
            "caminho": str(d.get("caminho") if d.get("caminho") is not None else PC_DESTINO_PADRAO["caminho"])}


def _pc(paths, rom: Path, titulo: str, anterior: dict) -> dict:
    """Deck -> PC pela camada compartilhada de transferências (API /transferencias do agente de arquivos do PC:
    blocos, retomada do parcial e SHA-256 dos dois lados antes de renomear). Concluída só quando o agente diz
    "concluida". 13/12: antes usava a fila antiga dc/transferir, cuja tarefa no PC estava desativada."""
    from . import commander_web as W
    tid = anterior.get("transferencia")
    falhas = int(anterior.get("falhas", 0))
    if tid:
        try:
            lista = W._pc(paths, "GET", "/transferencias", timeout=8).get("transferencias", [])
        except (OSError, ValueError):
            return {"phase": "waiting_device", "message": "PC desligado ou agente parado: continua sozinho quando ele voltar.",
                    "transferencia": tid, "falhas": falhas}
        t = next((x for x in lista if x.get("id") == tid), None)
        if t and t.get("estado") == "concluida":
            return {"ok": True, "message": f"{titulo} no PC (SHA-256 conferido pelo agente).", "transferencia": tid}
        if t and t.get("estado") not in ("erro", "cancelada"):
            pct = int(100 * (t.get("feito") or 0) / max(1, t.get("bytes") or 1))
            msg = {"aguardando_equipamento": "Aguardando o PC ficar disponível."}.get(t.get("estado"), f"Copiando para o PC: {pct}%.")
            return {"phase": "copying" if t.get("estado") == "transferindo" else "waiting_device", "message": msg,
                    "transferencia": tid, "falhas": falhas, "progresso": pct}
        if t and t.get("estado") == "cancelada":
            return {"falha": "PC: transferência cancelada"}
        falhas += 1  # erro definitivo ou sumiu do agente: cria outra (o agente retoma do parcial pelo nome)
        if falhas >= MAX_FALHAS:
            return {"falha": "PC: " + ((t or {}).get("erro") or "transferência falhou")}
    try:
        t = W._pc(paths, "POST", "/transferencias", {"itens": [{"dispositivo": "deck", "absoluto": str(rom)}],
                                                       "destino": _pc_destino(paths), "pedido_por": "entrega"}, timeout=20)
    except OSError:
        return {"phase": "waiting_device", "message": "Na fila do PC: copia quando ele estiver ligado.", "falhas": falhas}
    except ValueError as e:  # o agente recusou (pasta não existe, destino não autorizado): avisa o motivo exato
        return {"phase": "waiting_device", "message": f"O PC recusou: {e}.", "falhas": falhas + 1} \
            if falhas + 1 < MAX_FALHAS else {"falha": f"PC: {e}"}
    return {"phase": "copying", "message": "Copiando para o PC.", "transferencia": t.get("id"), "falhas": falhas}


def _passo(paths, store, op) -> dict:
    p = op.params
    rom, espera = _rom(store, p)
    if espera:
        return espera
    if not rom.is_file():
        return {"falha": "arquivo de origem sumiu do Deck"}
    anterior = _res(op)
    if not anterior.get("origem_ok"):  # confere o conteúdo exato uma vez antes de mandar
        if rom.stat().st_size != p["size"] or _sha(rom) != p["sha256"]:
            return {"falha": "arquivo no Deck não corresponde ao conteúdo aprovado"}
    base = {"origem_ok": True, "rom": str(rom)}
    if p["destino"] == "pc":
        return base | _pc(paths, rom, p["titulo"], anterior)
    x = _na_biblioteca(paths, rom)
    if not x:
        return base | {"phase": "waiting_library", "message": "Aguardando o jogo entrar na biblioteca do Deck."}
    if p["destino"] == "rg505":
        return base | _rg505(paths, x, anterior)
    # celular: o app do aparelho escolhido busca pela chave e confirma (confirmar); a chave tem de servir ESTE arquivo
    from .api import arquivo_do_jogo
    f, motivo = arquivo_do_jogo(paths, x["chave"])
    if f is None or not _mesmo(f, rom):
        return {"falha": "o celular não consegue receber este arquivo: " + (motivo if f is None else
                                                                          "a chave aponta para outro arquivo")}
    return base | {"phase": "waiting_device", "chave": x["chave"],
                   "message": "Aguardando o celular baixar (abre o app no Wi-Fi da casa ou do Tailscale)."}


def processar(paths, store) -> list[str]:
    """Uma rodada: anda cada entrega pendente. Chamada pela manutenção do bot e ao fim de cada download."""
    from .lock import LockTimeout, OperationLock
    andou = []
    try:
        with OperationLock(Path(paths.state) / "entregas-worker.lock", "entregas", TYPE, timeout=0):
            with store.tx(critical=True) as db:  # sobra de um processo que caiu: volta para a fila
                db.execute("UPDATE operations SET state='pending' WHERE type=? AND state IN ('running','interrupted')",
                           (TYPE,))
            for (oid,) in store.conn.execute("SELECT id FROM operations WHERE type=? AND state='pending' ORDER BY seq",
                                             (TYPE,)).fetchall():
                op = store.claim(oid)
                if op is None:
                    continue
                try:
                    r = _passo(paths, store, op)
                except Exception as e:  # noqa: BLE001 - erro de um aparelho não trava os outros
                    r = {"phase": "retry", "message": f"Nova tentativa depois ({type(e).__name__})"}
                    if op.attempts >= MAX_FALHAS:
                        r = {"falha": r["message"]}
                if r.get("ok"):
                    store.finish(oid, True, result=r)
                elif r.get("falha"):
                    store.finish(oid, False, result=r, error=r["falha"])
                else:
                    _defer(store, oid, r)
                andou.append(oid)
    except LockTimeout:
        pass
    return andou


def para_aparelho(store, aparelho: str) -> list[dict]:
    """Entregas pendentes DESTE celular, já prontas para baixar do Deck."""
    out = []
    for r in store.conn.execute("SELECT id, params, result FROM operations WHERE type=? AND state='pending'", (TYPE,)):
        p, res = json.loads(r["params"]), json.loads(r["result"] or "{}")
        if p["destino"] == "celular" and p.get("aparelho") == aparelho and res.get("chave"):
            from .universal import CONSOLES
            out.append({"id": r["id"], "chave": res["chave"], "titulo": p["titulo"], "console": p["console"],
                        "console_nome": CONSOLES.get(p["console"], p["console"]),
                        "sha256": p["sha256"], "bytes": p["size"], "extensao": Path(res.get("rom") or "").suffix.lower()})
    return out


def confirmar(store, op_id: str, aparelho: str, sha256: str, tamanho) -> tuple[bool, str]:
    """O celular confirma com o SHA-256 do arquivo que gravou. Só o aparelho da entrega confirma."""
    op = store.get(str(op_id))
    if op is None or op.type != TYPE or op.params.get("destino") != "celular" or op.params.get("aparelho") != aparelho:
        return False, "entrega não encontrada para este aparelho"
    if op.state == "done":
        return True, "já confirmada"
    if op.state != "pending":
        return False, f"entrega em estado {op.state}"
    if sha256 != op.params["sha256"] or tamanho != op.params["size"]:
        return False, "arquivo no celular não corresponde (baixe de novo)"
    if store.claim(op.id) is None:
        return False, "entrega ocupada; tente de novo"
    store.finish(op.id, True, result=_res(op) | {"ok": True, "message": "Confirmado pelo celular (SHA-256)."})
    return True, "entrega confirmada"


def estado(store, op_id: str) -> dict | None:
    op = store.get(str(op_id))
    if op is None or op.type != TYPE:
        return None
    return {"id": op.id, "estado": op.state, "destino": op.params["destino"], "aparelho": op.params.get("aparelho"),
            "titulo": op.params["titulo"], "mensagem": _res(op).get("message") or op.error}
