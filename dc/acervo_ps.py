def formato(caminhos: list[str]) -> dict | None:
    # (a) ps4_pasta: 'eboot.bin' e 'sce_sys/param.sfo' compartilham prefixo X
    eboot_dict = {}
    param_dict = {}

    for p in caminhos:
        p_lower = p.lower()
        if p_lower == 'eboot.bin':
            eboot_dict[''] = ''
        elif p_lower.endswith('/eboot.bin'):
            prefix = p[:-10]
            eboot_dict[prefix.lower()] = prefix

        if p_lower == 'sce_sys/param.sfo':
            param_dict[''] = ''
        elif p_lower.endswith('/sce_sys/param.sfo'):
            prefix = p[:-len('/sce_sys/param.sfo')]
            param_dict[prefix.lower()] = prefix

    common_prefixes = set(eboot_dict.keys()) & set(param_dict.keys())
    if common_prefixes:
        chosen = sorted(common_prefixes)[0]
        return {'console': 'ps4', 'formato': 'ps4_pasta', 'raiz': eboot_dict[chosen]}

    # (b) ps3_pasta: X/PS3_GAME/USRDIR/EBOOT.BIN
    for p in caminhos:
        p_lower = p.lower()
        if p_lower == 'ps3_game/usrdir/eboot.bin':
            return {'console': 'ps3', 'formato': 'ps3_pasta', 'raiz': ''}
        elif p_lower.endswith('/ps3_game/usrdir/eboot.bin'):
            prefix = p[:-len('/ps3_game/usrdir/eboot.bin')]
            return {'console': 'ps3', 'formato': 'ps3_pasta', 'raiz': prefix}

    # (c) 1º .pkg em ordem alfabética
    pkg_paths = [p for p in caminhos if p.lower().endswith('.pkg')]
    if pkg_paths:
        first_pkg = sorted(pkg_paths)[0]
        first_pkg_lower = first_pkg.lower()
        if 'cusa' in first_pkg_lower:
            return {'console': 'ps4', 'formato': 'ps4_pkg', 'raiz': first_pkg}
        if any(k in first_pkg_lower for k in ['npub', 'npeb', 'bles', 'bces', 'blus', 'bcus']):
            return {'console': 'ps3', 'formato': 'ps3_pkg', 'raiz': first_pkg}
        return None

    # (d) 1º .iso em ordem alfabética com 'ps3' ou 'bles'/'blus'/'bces'/'bcus' no caminho
    iso_paths = [
        p for p in sorted(caminhos)
        if p.lower().endswith('.iso') and any(k in p.lower() for k in ['ps3', 'bles', 'blus', 'bces', 'bcus'])
    ]
    if iso_paths:
        return {'console': 'ps3', 'formato': 'ps3_iso', 'raiz': iso_paths[0]}

    return None


def estado_port(formato: str | None, integro: bool) -> str:
    if not integro:
        return 'integridade_falhou'

    if formato is None:
        return 'aguardando_analise'

    if formato in ('ps4_pasta', 'ps3_pasta'):
        return 'aguardando_analise_port'

    if formato == 'ps3_iso':
        return 'aguardando_extracao'

    if isinstance(formato, str) and formato.endswith('_pkg'):
        return 'aguardando_componentes'

    raise ValueError(f"Formato inválido: {formato}")


def conferir(esperado: dict[str, str], atual: dict[str, str]) -> dict:
    faltando = []
    divergentes = []
    extras = []

    for caminho, sha in esperado.items():
        if caminho not in atual:
            faltando.append(caminho)
        elif atual[caminho] != sha:
            divergentes.append(caminho)

    for caminho in atual:
        if caminho not in esperado:
            extras.append(caminho)

    faltando.sort()
    divergentes.sort()
    extras.sort()

    ok = len(faltando) == 0 and len(divergentes) == 0 and len(extras) == 0

    return {
        'ok': ok,
        'faltando': faltando,
        'divergentes': divergentes,
        'extras': extras,
    }
