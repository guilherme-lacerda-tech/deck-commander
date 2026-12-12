import re


def agrupar(nomes):
    grupos = {}
    for n in nomes:
        m = re.match(r"^(.+)\.666(\d\d)$", n)
        if m:
            base, idx, ini = m.group(1), int(m.group(2)), 0
        else:
            m = re.match(r"^(.+)\.(\d{3})$", n)
            if not m:
                continue
            base, idx, ini = m.group(1), int(m.group(2)), 1
        g = grupos.setdefault(base, {"ini": ini, "partes": {}})
        g["partes"][idx] = n
    out = []
    unicos = set(nomes)
    for base in sorted(grupos):
        g = grupos[base]
        idxs = sorted(g["partes"])
        falt = [i for i in range(g["ini"], idxs[-1] + 1) if i not in g["partes"]]
        out.append({"base": base, "partes": [g["partes"][i] for i in idxs],
                    "completo": not falt and idxs[0] == g["ini"], "faltando": falt,
                    "conflito": base in unicos})
    return out
