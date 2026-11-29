"""Saves do RG505 com histórico e na nuvem (melhoria aprovada 9; 2.0 §14 e Mobile §19).

O agente do PC (tools/pc/rg505_agente.py) confere a impressão digital de cada save no RG505 (PPSSPP, DuckStation,
AetherSX2, Citra, saves de cartucho .sav/.srm ao lado das ROMs). Quando algo mudou, manda um pacote para
~/Backups/DeckCommander/rg505-saves/<data>/ no Deck. Aqui: a retenção é a mesma da Time Machine (5 mais novas + 1 por
dia na semana + 1 por semana por 8 semanas) e a pasta entra na nuvem (dc/nuvem.py). É cópia com histórico, nunca
sincronização que apaga: o RG505 nunca recebe nada daqui sozinho.
"""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path


def pasta(home: Path | None = None) -> Path:
    import os
    base = Path(os.environ.get("DC_BACKUP_DIR") or (home or Path.home()) / "Backups/DeckCommander")
    return base / "rg505-saves"


def receber(origem_tgz: Path, manifesto: str, home: Path | None = None, agora: float | None = None) -> Path:
    """Guarda um pacote vindo do agente numa pasta nova com a data; aplica a retenção."""
    from datetime import datetime, timezone
    from .copia_saves import reter
    import tarfile
    try:  # o Deck também confere: pacote que não abre nunca entra no histórico
        with tarfile.open(origem_tgz) as t:
            sum(1 for _ in t)
    except (tarfile.TarError, OSError, EOFError) as e:
        raise ValueError(f"pacote de saves corrompido, recusado: {e}")
    nome = datetime.fromtimestamp(agora or time.time(), timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
    dest = pasta(home) / nome
    tmp = dest.with_name(nome + ".parcial")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    shutil.copy2(origem_tgz, tmp / "saves.tgz")
    (tmp / "manifesto.txt").write_text(manifesto, "utf-8")
    tmp.replace(dest)
    todas = [p for p in pasta(home).iterdir() if p.is_dir() and not p.name.endswith(".parcial")]
    fica = reter(todas, agora or time.time())
    for velha in todas:
        if velha not in fica:
            shutil.rmtree(velha, ignore_errors=True)
    return dest


def historico(home: Path | None = None) -> list[dict]:
    out = []
    for p in sorted((x for x in pasta(home).glob("*") if x.is_dir() and not x.name.endswith(".parcial")), reverse=True):
        try:
            n = len([ln for ln in (p / "manifesto.txt").read_text("utf-8").splitlines() if ln.strip()])
        except OSError:
            n = 0
        out.append({"nome": p.name, "arquivos": n, "tamanho": (p / "saves.tgz").stat().st_size if (p / "saves.tgz").exists() else 0})
    return out


def texto(home: Path | None = None) -> str:
    h = historico(home)
    if not h:
        return "Nenhuma cópia dos saves do RG505 ainda (o agente do PC copia quando algum save muda)."
    linhas = ["Cópias dos saves do RG505 (1 = mais nova; também vão para a nuvem):"]
    linhas += [f"{i}. {c['nome'].replace('_', ' ')} UTC · {c['arquivos']} saves · {c['tamanho'] // 1024} KB"
               for i, c in enumerate(h[:12], 1)]
    return "\n".join(linhas)


def main(argv: list[str]) -> int:
    if argv[:1] == ["receber"] and len(argv) >= 3:
        print(receber(Path(argv[1]), Path(argv[2]).read_text("utf-8")))
        return 0
    print(texto())
    return 0


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.argv[1:]))
