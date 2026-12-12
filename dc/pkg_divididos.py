def agrupar(nomes: list[str]) -> list[dict]:
    groups = {}

    for nome in nomes:
        # Padrão 1: sufixo '.666' + 2 dígitos
        if len(nome) >= 6 and nome[-6:-2] == ".666" and nome[-2:].isdigit():
            base = nome[:-6]
            idx = int(nome[-2:])
            inicial = 0
        # Padrão 2: sufixo '.' + 3 dígitos
        elif len(nome) >= 4 and nome[-4] == "." and nome[-3:].isdigit():
            base = nome[:-4]
            idx = int(nome[-3:])
            inicial = 1
        else:
            continue

        if base not in groups:
            groups[base] = {"partes": {}, "inicial": inicial}
        else:
            groups[base]["inicial"] = min(groups[base]["inicial"], inicial)

        groups[base]["partes"][idx] = nome

    resultado = []
    nomes_set = set(nomes)

    for base in sorted(groups.keys()):
        partes_dict = groups[base]["partes"]
        inicial = groups[base]["inicial"]

        indices_ordenados = sorted(partes_dict.keys())
        partes = [partes_dict[i] for i in indices_ordenados]

        maior_indice = max(indices_ordenados) if indices_ordenados else inicial - 1

        faltando = [i for i in range(inicial, maior_indice + 1) if i not in partes_dict]
        completo = len(faltando) == 0
        conflito = base in nomes_set

        resultado.append(
            {
                "base": base,
                "partes": partes,
                "completo": completo,
                "faltando": faltando,
                "conflito": conflito,
            }
        )

    return resultado
