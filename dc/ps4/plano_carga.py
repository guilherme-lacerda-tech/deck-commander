def plano(phdrs, pagina=0x4000):
    if pagina <= 0:
        raise ValueError("pagina invalida")

    def campo(phdr, nome):
        if isinstance(phdr, dict):
            return phdr[nome]
        return getattr(phdr, nome)

    segmentos = []
    for phdr in phdrs:
        tipo = campo(phdr, "p_type")
        if tipo not in (1, 0x61000010):
            continue
        flags = campo(phdr, "p_flags")
        vaddr = campo(phdr, "p_vaddr")
        memsz = campo(phdr, "p_memsz")

        inicio = (vaddr // pagina) * pagina
        fim_bruto = vaddr + memsz
        fim = ((fim_bruto + pagina - 1) // pagina) * pagina if fim_bruto else 0
        tamanho = fim - inicio

        prot = ""
        if flags & 4:
            prot += "r"
        if flags & 2:
            prot += "w"
        if flags & 1:
            prot += "x"

        segmentos.append({"vaddr": inicio, "tamanho": tamanho, "prot": prot})

    ordenados = sorted(segmentos, key=lambda s: s["vaddr"])
    for anterior, atual in zip(ordenados, ordenados[1:]):
        if atual["vaddr"] < anterior["vaddr"] + anterior["tamanho"]:
            raise ValueError("segmentos sobrepostos apos alinhamento")

    if segmentos:
        inicio_min = min(s["vaddr"] for s in segmentos)
        fim_max = max(s["vaddr"] + s["tamanho"] for s in segmentos)
        total = fim_max - inicio_min
    else:
        total = 0

    return {"segmentos": segmentos, "total": total}
