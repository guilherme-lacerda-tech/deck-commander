"""SBOM e auditoria de dependências (OE-17-21, OE-17-22).

Gera docs/SBOM.md com tudo de terceiros que o Deck Commander usa e consulta a base pública OSV (osv.dev) para
vulnerabilidades conhecidas nas versões exatas. Roda no PC:  python tools/sbom.py [deck@ip]
- Python no Deck: pacotes do venv (pip freeze) — PyPI.
- App Android: dependências com versão explícita no app/build.gradle.kts — Maven.
- Plugin do Decky: package.json — npm.
- Emuladores (flatpak) e AppImages: listados com versão; o OSV não cobre esse tipo, então não são auditados aqui
  (o guardião testa cada atualização deles).
Só nomes e versões de pacotes saem para o osv.dev; nada pessoal.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import urllib.request
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CHAVE = str(Path.home() / ".ssh/deck_commander_ed25519")


def pypi(freeze: str) -> list[tuple[str, str]]:
    out = []
    for ln in freeze.splitlines():
        m = re.match(r"^([A-Za-z0-9_.\-]+)==([^\s;]+)", ln.strip())
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def maven(gradle: str) -> list[tuple[str, str]]:
    return [(f"{g}:{a}", v) for g, a, v in re.findall(r'"([\w.\-]+):([\w.\-]+):([\w.\-]+)"', gradle)]


def npm(package_json: str) -> list[tuple[str, str]]:
    deps = json.loads(package_json).get("dependencies", {})
    return [(n, v.lstrip("^~")) for n, v in deps.items()]


def osv(pacotes: list[tuple[str, str, str]], abrir=None) -> dict:
    """pacotes: [(ecossistema, nome, versão)] -> {(eco,nome,versão): [ids de vulnerabilidade]}"""
    if not pacotes:
        return {}
    corpo = json.dumps({"queries": [{"package": {"ecosystem": e, "name": n}, "version": v} for e, n, v in pacotes]}).encode()
    req = urllib.request.Request("https://api.osv.dev/v1/querybatch", data=corpo,
                                 headers={"Content-Type": "application/json", "User-Agent": "DeckCommander-SBOM"})
    with (abrir or urllib.request.urlopen)(req, timeout=60) as r:
        res = json.loads(r.read()).get("results", [])
    return {p: [v["id"] for v in (r.get("vulns") or [])] for p, r in zip(pacotes, res)}


def _ssh(alvo: str, cmd: str) -> str:
    r = subprocess.run(["ssh", "-i", CHAVE, "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", alvo, cmd],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    return r.stdout if r.returncode == 0 else ""


def gerar(alvo: str | None, abrir=None) -> str:
    freeze = _ssh(alvo, "~/.local/share/deck-commander/venv/bin/python -m pip freeze; echo; python3 --version") if alvo else ""
    flat = _ssh(alvo, "flatpak list --app --columns=application,version,installation") if alvo else ""
    py = pypi(freeze)
    mv = maven((RAIZ / "mobile/app/build.gradle.kts").read_text(encoding="utf-8"))
    nm = npm((RAIZ / "decky-plugin/package.json").read_text(encoding="utf-8"))
    pacotes = [("PyPI", n, v) for n, v in py] + [("Maven", n, v) for n, v in mv] + [("npm", n, v) for n, v in nm]
    try:
        vulns = osv(pacotes, abrir)
        consulta = "ok"
    except Exception as e:  # noqa: BLE001
        vulns, consulta = {}, f"falhou ({type(e).__name__})"
    pyver = next((ln for ln in freeze.splitlines() if ln.startswith("Python ")), "Python (Deck não consultado)")
    linhas = [f"# SBOM e auditoria — {date.today():%d/%m/%Y}", "",
              "Gerado por `tools/sbom.py`. Vulnerabilidades: base pública OSV (osv.dev), consulta " + consulta + ".", "",
              f"Código do Deck Commander: só biblioteca padrão do Python ({pyver.strip()}), exceto os pacotes abaixo.", "",
              "| Ecossistema | Pacote | Versão | Vulnerabilidades conhecidas |", "|---|---|---|---|"]
    for p in pacotes:
        v = vulns.get(p)
        linhas.append(f"| {p[0]} | {p[1]} | {p[2]} | " + ("nenhuma" if v == [] else ", ".join(v) if v else "não consultado") + " |")
    linhas += ["", "## Emuladores e programas (não auditados pelo OSV; o guardião testa cada atualização)", "",
               "| Aplicativo | Versão | Instalação |", "|---|---|---|"]
    for ln in flat.splitlines():
        c = ln.split("\t")
        if len(c) >= 3:
            linhas.append(f"| {c[0]} | {c[1]} | {c[2]} |")
    if not flat:
        linhas.append("| (Deck não consultado) | | |")
    com = [p for p, v in vulns.items() if v]
    linhas += ["", f"**Resultado:** {len(com)} pacote(s) com vulnerabilidade conhecida." +
               (" Atualizar: " + ", ".join(f"{e}/{n} {v}" for e, n, v in com) if com else "")]
    return "\n".join(linhas) + "\n"


if __name__ == "__main__":
    texto = gerar(sys.argv[1] if len(sys.argv) > 1 else None)
    (RAIZ / "docs/SBOM.md").write_text(texto, encoding="utf-8")
    print(texto.splitlines()[-1])
