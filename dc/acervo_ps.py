import struct
from pathlib import Path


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


def inventario_psarc(caminho) -> list[dict]:
    if hasattr(caminho, 'read'):
        try:
            pos = caminho.tell()
        except Exception:
            pos = None
        data = caminho.read()
        if pos is not None:
            try:
                caminho.seek(pos)
            except Exception:
                pass
        if isinstance(data, str):
            data = data.encode()
    else:
        data = Path(caminho).read_bytes()

    if len(data) < 32 or not data.startswith(b'PSAR'):
        raise ValueError("Formato inválido: não é um PSAR")

    magic, version, comp_type, offset_dados, tam_entrada, qtd, tam_descomp, flags = struct.unpack('>4sI4sIIIII', data[:32])
    if magic != b'PSAR':
        raise ValueError("Formato inválido: não é um PSAR")
    if version != 0x10004:
        raise ValueError("Versão não suportada")
    if comp_type != b'lzma':
        raise ValueError("Compressão não suportada")
    if qtd == 0:
        return []
    if tam_entrada < 30:
        raise ValueError("Formato inválido: tamanho de entrada inválido")
    if offset_dados < 2 or offset_dados > len(data):
        raise ValueError("Formato inválido: offset de dados inválido")
    if 32 + qtd * tam_entrada > len(data):
        raise ValueError("Formato inválido: índice truncado")

    entries = []
    for i in range(qtd):
        off = 32 + i * tam_entrada
        if off + 30 > len(data):
            raise ValueError("Formato inválido: índice truncado")
        name16, idx, tam_bytes, off_bytes = struct.unpack('>16sI5s5s', data[off:off + 30])
        tam = int.from_bytes(tam_bytes, 'big')
        offset = int.from_bytes(off_bytes, 'big')
        entries.append({'idx': idx, 'tam': tam, 'offset': offset})

    names_len = struct.unpack_from('<H', data, offset_dados - 2)[0]
    names_start = offset_dados
    names_end = names_start + names_len
    if names_end > len(data):
        raise ValueError("Formato inválido: nomes truncados")

    if names_len == 0:
        names = [''] * qtd
    else:
        section = data[names_start:names_end]
        parts = section.split(b'\n')
        names = [p.split(b'\x00')[0].decode('utf-8', errors='ignore') for p in parts]
        if len(names) == qtd + 1 and names[-1] == '':
            names = names[:-1]

    if len(names) == qtd:
        return [{'nome': n, 'tamanho': e['tam']} for n, e in zip(names, entries)]

    if len(names) < qtd:
        data_start = names_end
        file_entries = [e for e in entries if e['offset'] >= data_start]
        if len(file_entries) == len(names):
            file_entries = sorted(file_entries, key=lambda e: e['offset'])
            return [{'nome': n, 'tamanho': e['tam']} for n, e in zip(names, file_entries)]
        padded = names + [''] * (qtd - len(names))
        return [{'nome': n, 'tamanho': e['tam']} for n, e in zip(padded, entries)]

    return [{'nome': n, 'tamanho': e['tam']} for n, e in zip(names[:qtd], entries)]
