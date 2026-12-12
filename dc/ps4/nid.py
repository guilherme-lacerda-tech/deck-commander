import base64
import hashlib

ALFABETO = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+-"
CHAR_MAP = {c: i for i, c in enumerate(ALFABETO)}
SALT = bytes.fromhex("518d64a635ded8c1e6b039b1c3e55230")


def nid(nome: str) -> str:
    """Gera o NID de 11 caracteres para um nome de símbolo PS4."""
    if not isinstance(nome, str) or not nome:
        raise ValueError("nome deve ser uma string não-vazia")

    digest = hashlib.sha1(nome.encode("utf-8") + SALT).digest()
    primeiros_8 = digest[:8]
    invertidos = primeiros_8[::-1]
    codificado = base64.b64encode(invertidos).decode("ascii").replace("/", "-")
    return codificado[:11]


def decodificar(simbolo: str) -> dict:
    """Parse 'NID#L#M' e retorna dicionário com nid, biblioteca e módulo."""
    if not isinstance(simbolo, str):
        raise ValueError("simbolo deve ser uma string")

    partes = simbolo.split("#")
    if len(partes) != 3:
        raise ValueError(f"Formato inválido: {simbolo}")

    nid_val, l_str, m_str = partes
    if len(nid_val) != 11:
        raise ValueError(f"NID deve ter 11 caracteres: {nid_val}")

    if not l_str or not all(c in CHAR_MAP for c in l_str):
        raise ValueError(f"L inválido: {l_str}")

    if not m_str or not all(c in CHAR_MAP for c in m_str):
        raise ValueError(f"M inválido: {m_str}")

    bib_val = 0
    for c in l_str:
        bib_val = bib_val * 64 + CHAR_MAP[c]

    mod_val = 0
    for c in m_str:
        mod_val = mod_val * 64 + CHAR_MAP[c]

    return {"nid": nid_val, "biblioteca": bib_val, "modulo": mod_val}


def resolver(simbolos: list[str], nomes: list[str]) -> dict[str, str | None]:
    """Mapeia símbolos codificados para nomes de funções conhecidos."""
    nid_map = {nid(nome): nome for nome in nomes}
    resultado = {}
    for simbolo in simbolos:
        nid_val = simbolo.split("#")[0] if "#" in simbolo else simbolo
        resultado[simbolo] = nid_map.get(nid_val, None)
    return resultado
