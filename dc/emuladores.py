"""Update Guardian 2.0 dos emuladores (2.0 §16): ver versões, fixar, liberar e voltar para a versão anterior.

Complementa o guardião (dc/guardiao.py), que já testa cada atualização e desfaz sozinho se quebrou.
- /emuladores: versão de cada um, se tem atualização esperando e se está fixado (o Steam/Discover não o atualiza).
- /emulador fixar <nome>: `flatpak mask` — fica na versão atual até /emulador liberar.
- /emulador voltar <nome>: volta para a versão anterior conhecida pelo guardião e fixa (as configurações ficam:
  o guardião guarda cópia delas a cada versão).
Instalação "system" (ex.: PCSX2 no Deck do dono) precisa de senha de administrador para fixar/voltar: isso é dito
em vez de fingir que fez.
"""
from __future__ import annotations

import subprocess

from .guardiao import EMULADORES


def _flatpaks(run=subprocess.run) -> dict[str, dict]:
    r = run(["flatpak", "list", "--app", "--columns=application,version,installation,active"],
            capture_output=True, text=True, timeout=60)
    out = {}
    for ln in (r.stdout or "").splitlines():
        p = ln.split("\t")
        if len(p) >= 3:
            out[p[0]] = {"versao": p[1], "instalacao": p[2], "commit": p[3] if len(p) > 3 else ""}
    return out


def _mascarados(instalacao: str, run=subprocess.run) -> set[str]:
    r = run(["flatpak", "mask", f"--{instalacao}"], capture_output=True, text=True, timeout=30)
    return {ln.strip() for ln in (r.stdout or "").splitlines() if ln.strip()}


def _atualizacoes(instalacao: str, run=subprocess.run) -> set[str]:
    try:
        r = run(["flatpak", "remote-ls", "--updates", f"--{instalacao}", "--columns=application"],
                capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return set()
    return {ln.strip() for ln in (r.stdout or "").splitlines() if ln.strip()}


def listar(run=subprocess.run) -> list[dict]:
    fp = _flatpaks(run)
    masc = {i: _mascarados(i, run) for i in ("user", "system")}
    upd = {i: _atualizacoes(i, run) for i in ("user", "system")}
    out = []
    for nome, e in EMULADORES.items():
        if e["tipo"] != "flatpak" or e["id"] not in fp:
            continue
        f = fp[e["id"]]
        inst = f["instalacao"] if f["instalacao"] in ("user", "system") else "user"
        out.append({"nome": nome, "id": e["id"], "versao": f["versao"], "instalacao": inst,
                    "fixado": e["id"] in masc[inst], "atualizacao": e["id"] in upd[inst]})
    return out


def texto(run=subprocess.run, estado: dict | None = None) -> str:
    itens = listar(run)
    if not itens:
        return "Nenhum emulador flatpak encontrado."
    linhas = ["Emuladores:"]
    for x in itens:
        marcas = []
        if x["fixado"]:
            marcas.append("🔒 fixado")
        if x["atualizacao"]:
            marcas.append("atualização esperando" + (" (não instala: fixado)" if x["fixado"] else ""))
        anteriores = len((estado or {}).get(x["nome"], {}).get("anteriores", []))
        if anteriores:
            marcas.append(f"{anteriores} versão(ões) anterior(es) guardada(s)")
        linhas.append(f"• {x['nome']} {x['versao']}" + (f" — {', '.join(marcas)}" if marcas else ""))
    linhas.append("Toda atualização é testada pelo guardião; se quebrar, ele volta sozinho.\n"
                  "/emulador fixar <nome> · /emulador liberar <nome> · /emulador voltar <nome>")
    return "\n".join(linhas)


def _achar(nome: str) -> str | None:
    n = nome.strip().lower()
    return next((k for k in EMULADORES if k.lower() == n or k.lower().startswith(n)), None)


def fixar(nome: str, ligar: bool, run=subprocess.run) -> str:
    k = _achar(nome)
    if not k or EMULADORES[k]["tipo"] != "flatpak":
        return "Emulador não encontrado (veja /emuladores)."
    x = next((x for x in listar(run) if x["nome"] == k), None)
    if not x:
        return f"{k} não está instalado."
    if x["instalacao"] == "system":
        return (f"{k} está instalado para o sistema inteiro: fixar ou liberar pede a senha de administrador do Deck. "
                f"No modo desktop, no Konsole: sudo flatpak mask {'' if ligar else '--remove '}{x['id']}")
    args = ["flatpak", "mask", "--user"] + ([] if ligar else ["--remove"]) + [x["id"]]
    r = run(args, capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        return f"Não consegui: {(r.stderr or '').strip()[:150]}"
    return f"{k} {'fixado na versão ' + x['versao'] + ': não atualiza até /emulador liberar' if ligar else 'liberado: volta a atualizar normalmente'}."


def voltar(nome: str, guardiao, run=subprocess.run) -> str:
    k = _achar(nome)
    if not k:
        return "Emulador não encontrado (veja /emuladores)."
    anteriores = guardiao.estado.get(k, {}).get("anteriores", [])
    if not anteriores:
        return f"Ainda não tenho versão anterior do {k} guardada (o guardião guarda a partir da próxima atualização)."
    x = next((x for x in listar(run) if x["nome"] == k), None)
    if x and x["instalacao"] == "system":
        return (f"{k} está instalado para o sistema: voltar pede senha de administrador. No Konsole: "
                f"sudo flatpak update --commit={anteriores[-1]['versao']} {x['id']} && sudo flatpak mask {x['id']}")
    ok = guardiao.voltar_versao(k, anteriores[-1]["versao"])
    return (f"{k} voltou para a versão anterior e ficou fixado. /emulador liberar {k.lower()} volta a atualizar."
            if ok else f"Não consegui voltar o {k} (o Flathub pode não ter mais aquela versão).")
