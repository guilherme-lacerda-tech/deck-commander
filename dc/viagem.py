"""Modo viagem (2.0 §20): prepara o Deck para ficar fora de casa e evita surpresas no caminho.

/viagem <dias> [jogos separados por vírgula]  → confere e mostra a lista final; liga o modo até a volta.
/viagem fim → desliga antes.
Enquanto ativo: nenhuma atualização automática (Deck Commander e ports) — o que funciona hoje continua igual.
Não afirma que um jogo funciona offline sem saber: jogos do PC por streaming (console "pc" remoto) precisam de
internet e são apontados; jogos com emulador local rodam sem internet.
"""
from __future__ import annotations

import time
from pathlib import Path

from .arquivo_json import gravar, ler


def _path(paths):
    return paths.state / "viagem.json"


def ativa(paths, agora: float | None = None) -> bool:
    v = ler(_path(paths), {})
    return bool(v.get("ate")) and (agora or time.time()) < v["ate"]


def encerrar(paths) -> str:
    gravar(_path(paths), {})
    return "Modo viagem desligado: atualizações automáticas voltam ao normal."


def preparar(paths, dias: int, jogos_txt: str = "", agora: float | None = None, checar=None) -> str:
    """checar: dict injetável nos testes {espaco_gb, backup_dias, nuvem, problemas_deck}."""
    from . import universal as U
    agora = agora or time.time()
    c = checar if checar is not None else _checar(paths)
    linhas = [f"Modo viagem: {dias} dia(s)"]
    ok = True
    if c["espaco_gb"] is not None:
        bom = c["espaco_gb"] >= 20
        ok &= bom
        linhas.append(f"{'✅' if bom else '⚠️'} Espaço livre: {c['espaco_gb']} GB" + ("" if bom else " — pouco para a viagem"))
    if c["backup_dias"] is None:
        ok = False
        linhas.append("⚠️ Backup: nenhum encontrado — faça um antes de sair (/sos não apaga nada; o backup diário roda na tomada)")
    else:
        bom = c["backup_dias"] <= 2
        ok &= bom
        linhas.append(f"{'✅' if bom else '⚠️'} Backup: último há {c['backup_dias']} dia(s)")
    linhas.append(("✅ Saves na nuvem: " + c["nuvem"]) if c["nuvem"] else "ℹ️ Saves na nuvem não configurados (os saves ficam só no Deck)")
    for p in c["problemas_deck"][:5]:
        ok = False
        linhas.append(f"⚠️ {p}")
    bib = U.biblioteca(paths)
    if jogos_txt.strip():
        escolhidos = []
        for nome in [x.strip() for x in jogos_txt.split(",") if x.strip()]:
            achados = [x for x in U.achar(bib, nome) if "deck" in x["aparelhos"]]
            escolhidos.append((nome, achados[0] if achados else None))
    else:
        escolhidos = [(x["titulo"], x) for x in U.o_que_jogar(paths, n=5) if "deck" in x["aparelhos"]]
    if escolhidos:
        linhas.append("\nJogos:")
    for nome, x in escolhidos:
        if x is None:
            ok = False
            linhas.append(f"⚠️ {nome}: não está instalado no Deck")
        elif x["console"] == "pc":
            linhas.append(f"🌐 {x['titulo']}: jogo do PC — sem internet não abre (é pelo PC de casa)")
        else:
            linhas.append(f"✅ {x['titulo']} ({U.CONSOLES.get(x['console'], x['console'])}): roda no próprio Deck, sem internet")
    gravar(_path(paths), {"ate": agora + dias * 86400, "desde": agora})
    linhas.append("\nAtualizações automáticas pausadas até a volta (/viagem fim desliga antes).")
    linhas.append("✅ Pronto para viajar." if ok else "⚠️ Veja os pontos acima antes de sair.")
    return "\n".join(linhas)


def _checar(paths) -> dict:
    import shutil
    from . import health
    from .store import Store
    try:
        espaco = round(shutil.disk_usage(Path.home()).free / 1e9)
    except OSError:
        espaco = None
    backups = [p.stat().st_mtime for p in paths.backups.glob("*") if p.is_file() or (p.is_dir() and any(p.iterdir()))]
    backup_dias = round((time.time() - max(backups)) / 86400) if backups else None
    nuvem = ""
    try:
        from . import nuvem as N
        n, _ = N.do_deck()
        if n.configurada():
            nuvem = (n.resumo() or "configurada").splitlines()[0]
    except Exception:  # noqa: BLE001
        pass
    try:
        probs = [f"{x.problem}: {x.detail}" for x in health.diagnose(paths, Store(paths.db), repair=False) if not x.ok]
    except Exception:  # noqa: BLE001
        probs = []
    return {"espaco_gb": espaco, "backup_dias": backup_dias, "nuvem": nuvem, "problemas_deck": probs}
