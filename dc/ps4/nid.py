import hashlib
import base64


def nid(nome: str) -> str:
    if not isinstance(nome, str) or nome == '':
        raise ValueError("nome deve ser uma string não-vazia")
    salt = bytes.fromhex('518d64a635ded8c1e6b039b1c3e55230')
    digest = hashlib.sha1(nome.encode('utf-8') + salt).digest()
    primeiros_8 = digest[:8]
    invertidos = primeiros_8[::-1]
    alfabeto_custom = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
    alfabeto_padrao = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
    # base64 padrão usa '+/' e '='; o alfabeto customizado substitui '/' por '-'
    codificado = base64.b64encode(invertidos).decode('ascii')
    codificado = codificado.replace('/', '-')
    return codificado[:11]


def decodificar(simbolo: str) -> dict:
    partes = simbolo.split('#')
    if len(partes) != 3:
        raise ValueError(f"Formato inválido: {simbolo}")
    nid_val, l_b64, m_b64 = partes
    # Mapear '-' de volta para '/'
    l_b64 = l_b64.replace('-', '/')
    m_b64 = m_b64.replace('-', '/')
    # Adicionar padding se necessário
    while len(l_b64) % 4 != 0:
        l_b64 += '='
    while len(m_b64) % 4 != 0:
        m_b64 += '='
    l_bytes = base64.b64decode(l_b64)
    m_bytes = base64.b64decode(m_b64)
    return {
        'nid': nid_val,
        'biblioteca': l_bytes.decode('utf-8'),
        'modulo': m_bytes.decode('utf-8')
    }


def resolver(simbolos: list[str], nomes: list[str]) -> dict[str, str | None]:
    nid_map = {}
    for nome in nomes:
        nid_val = nid(nome)
        nid_map[nid_val] = nome
    
    resultado = {}
    for simbolo in simbolos:
        if '#' in simbolo:
            nid_val = simbolo.split('#')[0]
        else:
            nid_val = simbolo
        
        resultado[simbolo] = nid_map.get(nid_val, None)
    
    return resultado
