import hashlib
import base64


def nid(nome: str) -> str:
    salt = bytes.fromhex('518d64a635ded8c1e6b039b1c3e55230')
    digest = hashlib.sha1(nome.encode('utf-8') + salt).digest()
    primeiros_8 = digest[:8]
    invertidos = primeiros_8[::-1]
    alfabeto = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+-'
    codificado = base64.b64encode(invertidos).decode('ascii')
    # base64.b64encode usa '+/' e '='; precisamos mapear para o alfabeto customizado
    # O alfabeto customizado é 'A-Z', 'a-z', '0-9', '+', '-'
    # base64 padrão: 'A-Z', 'a-z', '0-9', '+', '/', '='
    # Mapeamento: '/' -> '-'
    codificado = codificado.replace('/', '-')
    return codificado[:11]


def decodificar(simbolo: str) -> dict:
    partes = simbolo.split('#')
    if len(partes) != 3:
        raise ValueError(f"Formato inválido: {simbolo}")
    nid_val, l_b64, m_b64 = partes
    # Decodificar L e M do Base64 com alfabeto customizado
    # Alfabeto customizado: 'A-Z', 'a-z', '0-9', '+', '-'
    # Base64 padrão: 'A-Z', 'a-z', '0-9', '+', '/', '='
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
    # Pré-computar NIDs dos nomes conhecidos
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
