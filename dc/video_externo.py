import os
from pathlib import Path


def selecionar(nome, mapa, pasta, quadro_original, quadro_hd, legenda_ok=False):
    if not isinstance(nome, str) or not isinstance(mapa, dict) or not isinstance(pasta, (str, Path)):
        raise ValueError("Tipo inválido para argumentos")
    if not isinstance(quadro_original, int) or not isinstance(quadro_hd, int):
        raise ValueError("Quadros devem ser inteiros")
    if quadro_original < 0 or quadro_hd < 0:
        raise ValueError("Quadros devem ser não negativos")

    pasta = Path(pasta)
    nome_upper = nome.upper()
    if nome_upper not in mapa:
        return None

    base_hd = mapa[nome_upper]
    if not isinstance(base_hd, str):
        return None

    # Verifica path traversal e subdiretórios
    if os.path.isabs(base_hd) or '..' in base_hd.split(os.sep) or base_hd.startswith(('.', '/')):
        return None

    caminho_hd = pasta / base_hd
    if not caminho_hd.is_file() or caminho_hd.is_symlink():
        return None

    try:
        abs_pasta = pasta.resolve()
        abs_caminho = caminho_hd.resolve()
    except Exception:
        return None
    if not abs_caminho.is_relative_to(abs_pasta):
        return None

    if abs(quadro_hd - quadro_original) > 1:
        return None

    if not legenda_ok:
        return None

    return str(caminho_hd)
