"""Commander Remaster, etapa D ("extrair e catalogar os recursos UMA vez") — God of War (PS2).

Lê o índice GODOFWAR.TOC (entradas de 24 bytes: nome[12], u32, u32 tamanho, u32 setor — formato documentado pelo port
da comunidade, manual/reference/research-log.md) e o PART1.PAK do disco do dono. Só lê; nunca altera o disco.

    python -m dc.native.recursos_gow catalogo <iso>               -> JSON: tipos, quantidades, tamanhos
    python -m dc.native.recursos_gow extrair <iso> <pasta> [EXT ...] -> copia os recursos (ex.: VPK) para staging,
                                                                    com MANIFESTO (sha256) para o cache por conteúdo
"""
from __future__ import annotations

import hashlib
import json
import struct
import sys
from collections import Counter
from pathlib import Path

SETOR = 2048


def _iso_arquivo(iso, nome: str) -> tuple[int, int]:
    """(deslocamento, tamanho) de um arquivo da raiz de um ISO 9660."""
    iso.seek(16 * SETOR)
    pvd = iso.read(SETOR)
    raiz = pvd[156:190]
    ext, tam = struct.unpack_from("<I", raiz, 2)[0], struct.unpack_from("<I", raiz, 10)[0]
    iso.seek(ext * SETOR)
    dados, i = iso.read(tam), 0
    while i < len(dados):
        n = dados[i]
        if n == 0:
            i = (i // SETOR + 1) * SETOR
            continue
        nl = dados[i + 32]
        nm = dados[i + 33:i + 33 + nl].decode("ascii", "replace").split(";")[0]
        if nm.upper() == nome.upper():
            return struct.unpack_from("<I", dados, i + 2)[0] * SETOR, struct.unpack_from("<I", dados, i + 10)[0]
        i += n
    raise FileNotFoundError(nome)


def ler_toc(dados: bytes) -> list[dict]:
    out = []
    for i in range(0, len(dados) - 23, 24):
        nome = dados[i:i + 12].split(b"\0")[0].decode("ascii", "replace")
        if not nome:
            continue
        _, tam, setor = struct.unpack_from("<III", dados, i + 12)
        out.append({"nome": nome, "tamanho": tam, "setor": setor})
    return out


def entradas(iso_path: Path) -> list[dict]:
    with open(iso_path, "rb") as iso:
        off, tam = _iso_arquivo(iso, "GODOFWAR.TOC")
        iso.seek(off)
        return ler_toc(iso.read(tam))


def catalogo(iso_path: Path) -> dict:
    es = entradas(iso_path)
    unicos = {(e["nome"], e["setor"]): e for e in es}.values()  # o TOC repete entradas (mesmo arquivo citado várias vezes)
    tipos = Counter(Path(e["nome"]).suffix.upper() or "(sem)" for e in unicos)
    bytes_tipo: Counter = Counter()
    for e in unicos:
        bytes_tipo[Path(e["nome"]).suffix.upper() or "(sem)"] += e["tamanho"]
    return {"entradas_toc": len(es), "recursos_unicos": len(unicos),
            "tipos": {t: {"quantidade": n, "mb": round(bytes_tipo[t] / 1e6, 1)} for t, n in tipos.most_common()}}


def extrair(iso_path: Path, pasta: Path, exts: list[str] | None = None) -> int:
    exts = {x.upper().lstrip(".") for x in exts} if exts else None
    pasta.mkdir(parents=True, exist_ok=True)
    feitos, manifesto = 0, []
    with open(iso_path, "rb") as iso:
        pak_off, pak_tam = _iso_arquivo(iso, "PART1.PAK")
        vistos = set()
        for e in entradas(iso_path):
            ext = Path(e["nome"]).suffix.upper().lstrip(".")
            if (exts and ext not in exts) or (e["nome"], e["setor"]) in vistos:
                continue
            vistos.add((e["nome"], e["setor"]))
            if e["setor"] * SETOR + e["tamanho"] > pak_tam:
                continue  # fora do PAK (outro volume/disco): não inventa dados
            iso.seek(pak_off + e["setor"] * SETOR)
            dados = iso.read(e["tamanho"])
            alvo = pasta / e["nome"]
            if alvo.exists() and alvo.stat().st_size == len(dados):
                alvo = pasta / f"{alvo.stem}.{e['setor']}{alvo.suffix}"
            alvo.write_bytes(dados)
            manifesto.append(f"{hashlib.sha256(dados).hexdigest()}  {alvo.name}")
            feitos += 1
    (pasta / "MANIFESTO.txt").write_text("\n".join(manifesto) + "\n", "utf-8")
    return feitos


def main(argv: list[str]) -> int:
    if argv[:1] == ["catalogo"] and len(argv) == 2:
        print(json.dumps(catalogo(Path(argv[1])), ensure_ascii=False, indent=1))
        return 0
    if argv[:1] == ["extrair"] and len(argv) >= 3:
        print(extrair(Path(argv[1]), Path(argv[2]), argv[3:] or None), "recurso(s) extraído(s)")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
