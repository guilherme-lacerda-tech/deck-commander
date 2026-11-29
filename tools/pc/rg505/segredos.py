"""Segredos do bot do RG505 cifrados com a proteção de dados do Windows (DPAPI, OE-22-8).

Antes: token do Telegram e senha do qBittorrent em texto puro no config.json. Agora ficam como "dpapi:<base64>":
só o mesmo usuário do Windows, neste PC, consegue abrir. Fora do Windows (testes), usa base64 marcado como
"b64:" — nunca é usado em produção, só para os testes rodarem no Linux do Deck.
"""
from __future__ import annotations

import base64
import os

CAMPOS = (("telegram_token",), ("qbit", "password"))


def _dpapi(dados: bytes, cifrar: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    buf = ctypes.create_string_buffer(dados, len(dados))
    entrada = BLOB(len(dados), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    saida = BLOB()
    f = ctypes.windll.crypt32.CryptProtectData if cifrar else ctypes.windll.crypt32.CryptUnprotectData
    if not f(ctypes.byref(entrada), None, None, None, None, 0x1, ctypes.byref(saida)):  # 0x1 = sem janela
        raise OSError("DPAPI falhou")
    try:
        return ctypes.string_at(saida.pbData, saida.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(saida.pbData)


def cifrar(texto: str) -> str:
    if os.name == "nt":
        return "dpapi:" + base64.b64encode(_dpapi(texto.encode(), True)).decode()
    return "b64:" + base64.b64encode(texto.encode()).decode()


def abrir(valor):
    if isinstance(valor, str) and valor.startswith("dpapi:"):
        return _dpapi(base64.b64decode(valor[6:]), False).decode()
    if isinstance(valor, str) and valor.startswith("b64:"):
        return base64.b64decode(valor[4:]).decode()
    return valor


def _caminho(cfg: dict, campo: tuple):
    d = cfg
    for k in campo[:-1]:
        d = d.get(k) if isinstance(d, dict) else None
        if d is None:
            return None, None
    return d, campo[-1]


def para_uso(cfg: dict) -> dict:
    """Config com os segredos abertos (só em memória)."""
    import copy
    c = copy.deepcopy(cfg)
    for campo in CAMPOS:
        d, k = _caminho(c, campo)
        if d is not None and d.get(k):
            d[k] = abrir(d[k])
    return c


def para_disco(cfg: dict) -> dict:
    """Config com os segredos cifrados (o que vai para o arquivo)."""
    import copy
    c = copy.deepcopy(cfg)
    for campo in CAMPOS:
        d, k = _caminho(c, campo)
        if d is not None and d.get(k) and not str(d[k]).startswith(("dpapi:", "b64:")):
            d[k] = cifrar(d[k])
    return c
