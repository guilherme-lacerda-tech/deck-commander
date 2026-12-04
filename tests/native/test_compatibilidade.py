from __future__ import annotations

import hashlib
import struct

import pytest

from dc.native import compatibilidade


def _elf32(texto: bytes) -> bytes:
    dados = bytearray(0x200)
    dados[:16] = b"\x7fELF\x01\x01\x01" + b"\0" * 9
    dados[16:52] = struct.pack("<HHIIIIIHHHHHH", 2, 8, 1, 0, 0, 0x100, 0, 52, 0, 0, 40, 3, 2)
    nomes = b"\0.text\0.shstrtab\0"
    dados[0x60:0x60 + len(texto)] = texto
    dados[0x80:0x80 + len(nomes)] = nomes
    secoes = (
        (0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        (1, 1, 6, 0, 0x60, len(texto), 0, 0, 4, 0),
        (7, 3, 0, 0, 0x80, len(nomes), 0, 0, 1, 0),
    )
    for indice, secao in enumerate(secoes):
        dados[0x100 + indice * 40:0x100 + (indice + 1) * 40] = struct.pack("<IIIIIIIIII", *secao)
    return bytes(dados)


def test_identidade_elf_mede_arquivo_e_texto(tmp_path):
    arquivo = tmp_path / "jogo.elf"
    arquivo.write_bytes(_elf32(b"codigo do jogo"))
    identidade = compatibilidade.identidade_elf(arquivo)
    assert identidade["text_sha1"] == hashlib.sha1(b"codigo do jogo").hexdigest()
    assert identidade["sha256"] == hashlib.sha256(arquivo.read_bytes()).hexdigest()


def test_verificar_rejeita_codigo_diferente(tmp_path):
    arquivo = tmp_path / "jogo.elf"
    arquivo.write_bytes(_elf32(b"codigo A"))
    resultado = compatibilidade.verificar(arquivo, text_sha1=hashlib.sha1(b"codigo B").hexdigest())
    assert not resultado["compativel"]
    assert not resultado["comparacoes"]["text_sha1"]


def test_identidade_rejeita_arquivo_sem_elf(tmp_path):
    arquivo = tmp_path / "nao-elf"
    arquivo.write_text("texto", encoding="utf-8")
    with pytest.raises(ValueError, match="não é ELF"):
        compatibilidade.identidade_elf(arquivo)
