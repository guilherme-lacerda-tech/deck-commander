import shutil
from pathlib import Path


def montar(pasta_orig, pasta_hd, pasta_saida, jogo):
    """Monta pacote de texturas para PCSX2."""
    if not isinstance(jogo, str) or not jogo or ".." in jogo or "/" in jogo or "\\" in jogo:
        raise ValueError("Jogo inválido")

    pasta_orig = Path(pasta_orig)
    pasta_hd = Path(pasta_hd)
    pasta_saida = Path(pasta_saida) / jogo
    pasta_saida.mkdir(parents=True, exist_ok=True)
    replacements = pasta_saida / "replacements"
    replacements.mkdir(exist_ok=True)

    copiados = 0
    iguais = 0

    for fo in sorted(pasta_orig.glob("*.png")):
        fh = pasta_hd / fo.name
        if not fh.exists():
            continue

        destino = replacements / fo.name
        if destino.exists():
            if destino.read_bytes() == fh.read_bytes():
                iguais += 1
            else:
                raise ValueError(f"Conflito: {fo.name} já existe com conteúdo diferente")
        else:
            shutil.copy2(fh, destino)
            copiados += 1

    return {"copiados": copiados, "iguais": iguais}
