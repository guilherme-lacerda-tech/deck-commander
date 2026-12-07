"""Lê o registro de quedas do GoW1 (PS2_QUEDAS) e diz onde e por que travou.

    python -m dc.quedas <registro.log> <iso do GoW1>
"""
import sys
from pathlib import Path

from dc.native.recursos_gow import entradas, _iso_arquivo


def ler(linha: str) -> dict:
    partes = linha.strip().split(" ; ")
    dados = {"quando": partes[0]}
    for p in partes[1:]:
        chave, _, valor = p.partition("=")
        dados[chave] = valor if chave == "video" else float(valor)
    return dados


def causa(d: dict) -> str:
    """Motivo provável, do mais específico para o mais geral."""
    motivos = []
    if d["vu_novos"]:
        motivos.append("compilação de programa vetorial (só na primeira vez)")
    if d["pipelines"] >= 3:
        motivos.append("compilação de shader da placa")
    if d["setores"] >= 256:
        motivos.append("carga do disco")
    if d["tex_hd"] >= 10:
        motivos.append("carga de textura HD")
    for chave, nome in (("gpu", "desenho (GS)"), ("vu1", "geometria (VU1)"), ("emu", "lógica do jogo")):
        if d[chave] >= 90:
            motivos.append(f"{nome} no limite ({d[chave]:.0f}%)")
    return ", ".join(motivos) or "sem motivo visível nos contadores"


def arquivo_do_setor(setor: int, base: int, tabela: list) -> str:
    rel = setor - base
    for e in tabela:
        if e["setor"] <= rel < e["setor"] + (e["tamanho"] + 2047) // 2048:
            return e["nome"]
    return f"setor {setor}"


def main(registro: str, iso: str) -> None:
    tabela = entradas(Path(iso))
    with open(iso, "rb") as f:
        base = _iso_arquivo(f, "PART1.PAK")[0] // 2048
    for linha in Path(registro).read_text(encoding="utf-8").splitlines():
        d = ler(linha)
        onde = arquivo_do_setor(int(d["setor"]), base, tabela)
        print(f"{d['quando']}  {d['perdido']:.0f} ms perdidos (pior quadro {d['pior']:.0f} ms)  "
              f"último arquivo lido: {onde}  último vídeo: {d['video']}\n    {causa(d)}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
