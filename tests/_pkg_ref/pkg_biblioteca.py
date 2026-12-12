import re

_RES = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}


def nome_seguro(texto):
    s = "".join("_" if (c in '<>:"/\\|?*' or ord(c) < 32) else c for c in texto)
    s = re.sub(r" {2,}", " ", s).strip(" .")
    s = s[:80].rstrip(" .")
    if s in ("", ".", ".."):
        return "_"
    if s.split(".")[0].upper() in _RES:
        s = "_" + s
    return s


def title_id_valido(tid):
    return isinstance(tid, str) and re.fullmatch(r"[A-Z]{4}\d{5}", tid) is not None


def tipo_conteudo(plataforma, categoria):
    c = (categoria or "").lower()
    if plataforma == "ps4":
        return {"gd": "base", "gp": "atualizacao", "ac": "dlc"}.get(c)
    if plataforma == "ps3":
        return {"dg": "base", "hg": "base", "gd": "atualizacao"}.get(c)
    raise ValueError("plataforma")


def caminho(plataforma, title_id, titulo, versao, tipo, extra=""):
    if plataforma not in ("ps3", "ps4"):
        raise ValueError("plataforma")
    if not title_id_valido(title_id):
        raise ValueError("title_id")
    if not isinstance(versao, str) or not re.fullmatch(r"\d{2}\.\d{2}", versao):
        raise ValueError("versao")
    n = nome_seguro(titulo or title_id)
    if tipo == "base":
        return f"{title_id}/{n}/{versao}"
    if tipo == "atualizacao":
        return f"{title_id}/{n}/{versao}-atualizacao"
    if tipo == "dlc":
        if not extra:
            raise ValueError("extra")
        return f"{title_id}/{n}/dlc/{nome_seguro(extra)}"
    raise ValueError("tipo")
