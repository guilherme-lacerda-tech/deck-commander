from dc import ports_nativos
def candidatos(paths, jogo: str, plataforma: str) -> list[dict]:
    r = []
    for p in ports_nativos.catalogo(paths):
        if (p.get("console") or "").casefold() != plataforma.casefold():
            continue
        if jogo.casefold() not in ((p.get("jogo") or "").casefold(), *(p.get("biblioteca") or [])):
            continue
        r.append({k: p[k] for k in ("id", "jogo", "console", "repo", "situacao", "dump") if k in p})
    return sorted(r, key=lambda x: x["id"])
