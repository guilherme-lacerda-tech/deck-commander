"""Identidade de executáveis ELF para gates de recompilação nativa."""
from __future__ import annotations

import hashlib
import struct
from pathlib import Path


def _secoes(dados: bytes) -> tuple[str, list[tuple[int, int, int]], bytes]:
    if dados[:4] != b"\x7fELF":
        raise ValueError("arquivo não é ELF")
    classe, ordem = dados[4], dados[5]
    if classe not in (1, 2) or ordem not in (1, 2):
        raise ValueError("ELF com classe ou endianness inválidos")
    prefixo = "<" if ordem == 1 else ">"
    formato = "HHIIIIIHHHHHH" if classe == 1 else "HHIQQQIHHHHHH"
    cabecalho = struct.unpack_from(prefixo + formato, dados, 16)
    shoff, shentsize, shnum, shstrndx = cabecalho[5], cabecalho[10], cabecalho[11], cabecalho[12]
    esperado = 40 if classe == 1 else 64
    if shentsize < esperado or not shnum or shstrndx >= shnum:
        raise ValueError("tabela de seções ELF inválida")
    secoes = []
    formato_secao = "IIIIIIIIII" if classe == 1 else "IIQQQQIIQQ"
    for indice in range(shnum):
        inicio = shoff + indice * shentsize
        if inicio + esperado > len(dados):
            raise ValueError("tabela de seções fora do arquivo")
        secao = struct.unpack_from(prefixo + formato_secao, dados, inicio)
        secoes.append((secao[0], secao[4], secao[5]))
    _, inicio_nomes, tamanho_nomes = secoes[shstrndx]
    if inicio_nomes + tamanho_nomes > len(dados):
        raise ValueError("nomes de seções fora do arquivo")
    return prefixo, secoes, dados[inicio_nomes:inicio_nomes + tamanho_nomes]


def _nome(nomes: bytes, deslocamento: int) -> str:
    if deslocamento >= len(nomes):
        raise ValueError("nome de seção inválido")
    return nomes[deslocamento:].split(b"\0", 1)[0].decode("ascii", "strict")


def identidade_elf(arquivo: str | Path) -> dict:
    """Mede o executável e sua seção ``.text`` sem executar seu conteúdo."""
    caminho = Path(arquivo)
    dados = caminho.read_bytes()
    _, secoes, nomes = _secoes(dados)
    for nome, inicio, tamanho in secoes:
        if _nome(nomes, nome) == ".text":
            if inicio + tamanho > len(dados):
                raise ValueError("seção .text fora do arquivo")
            texto = dados[inicio:inicio + tamanho]
            return {
                "arquivo": str(caminho), "tamanho": len(dados),
                "sha1": hashlib.sha1(dados).hexdigest(),
                "sha256": hashlib.sha256(dados).hexdigest(),
                "text_sha1": hashlib.sha1(texto).hexdigest(),
            }
    raise ValueError("ELF sem seção .text")


def verificar(arquivo: str | Path, *, text_sha1: str | None = None,
              sha256: str | None = None) -> dict:
    """Compara identidade conhecida, exigindo coincidência para cada gate informado."""
    identidade = identidade_elf(arquivo)
    esperados = {"text_sha1": text_sha1, "sha256": sha256}
    comparacoes = {chave: valor is None or identidade[chave] == valor.lower()
                   for chave, valor in esperados.items()}
    return {
        "identidade": identidade, "esperados": esperados,
        "compativel": all(comparacoes.values()), "comparacoes": comparacoes,
    }
