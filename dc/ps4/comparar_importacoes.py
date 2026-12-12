"""Compara importações PS4 por identidade; análise estática, sem execução.

Reutiliza `prepare` e `link_libc` de uma instalação confiável do bbport.
O resultado não atesta resolução HLE, suporte a módulos, nem compatibilidade.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys


def extrair(path: Path, scripts: Path) -> dict:
    sys.path.insert(0, str(scripts.resolve()))
    try:
        from prepare import parse_self, span, unpack
        from link_libc import encode_id
        elf, _, ph, _, missing = parse_self(path.read_bytes())
        dynamic = next(p for p in ph if p['type'] == 2)
        entries = []
        for offset in range(dynamic['offset'], dynamic['offset'] + dynamic['filesz'], 16):
            tag, value = unpack('<QQ', elf, offset)
            if not tag:
                break
            entries.append((tag, value))
        tags = dict(entries)
        lib = next(p for p in ph if p['type'] == 0x61000000)
        blob = span(elf, lib['offset'], lib['filesz'])
        strings = span(blob, tags[0x61000035], tags[0x61000037])

        def string(offset):
            span(strings, offset, 1)
            return strings[offset:strings.index(0, offset)].decode('ascii')

        libraries, modules = {}, {}
        for tag, value in entries:
            if tag in (0x61000013, 0x61000015, 0x6100000d, 0x6100000f):
                table = libraries if tag in (0x61000013, 0x61000015) else modules
                key = encode_id(value >> 48)
                identity = (string(value & 0xffffffff), (value >> 32) & 65535)
                if key in table and table[key] != identity:
                    raise ValueError('identificador de biblioteca ou módulo ambíguo')
                table[key] = identity
        table = span(blob, tags[0x61000039], tags[0x6100003f])
        if len(table) % 24:
            raise ValueError('tabela de símbolos inválida')
        symbols = []
        for offset in range(0, len(table), 24):
            n, _, _, section, _, _ = unpack('<IBBHQQ', table, offset)
            symbols.append((string(n), section))
        referenced = set()
        for ot, st in ((0x61000029, 0x6100002d), (0x6100002f, 0x61000031)):
            table = span(blob, tags[ot], tags[st])
            if len(table) % 24:
                raise ValueError('tabela de relocação inválida')
            for offset in range(0, len(table), 24):
                _, info, _ = unpack('<QQq', table, offset)
                kind, index = info & 0xffffffff, info >> 32
                if kind in (1, 6, 7) and not symbols[index][1]:
                    referenced.add(symbols[index][0])
        identities, unrecognized = set(), []
        for name in sorted(referenced):
            parts = name.split('#')
            if len(parts) == 3 and parts[1] in libraries and parts[2] in modules:
                library, module = libraries[parts[1]], modules[parts[2]]
                identities.add((parts[0], library[0], library[1], module[0], module[1]))
            else:
                unrecognized.append(name)
        return {'identidades': identities, 'nao_resolvidas': unrecognized,
                'headers_indisponiveis': len(missing)}
    finally:
        sys.path.pop(0)


def comparar(a: dict, b: dict) -> dict:
    common = a['identidades'] & b['identidades']
    counts = Counter(identity[1] for identity in common)
    return {'importacoes_primeiro': len(a['identidades']), 'importacoes_segundo': len(b['identidades']),
            'identidades_compartilhadas': len(common), 'bibliotecas_compartilhadas': dict(sorted(counts.items())),
            'identidades_nao_decodificadas': [len(a['nao_resolvidas']), len(b['nao_resolvidas'])],
            'ressalva': 'Identidade estática não comprova implementação, carregamento nem compatibilidade.'}


def gnm_no_codigo(a: dict, source: str) -> dict:
    """Triagem da tabela explícita do driver bbport; não considera outros resolvers."""
    imports = {identity[0] for identity in a['identidades'] if identity[1] == 'libSceGnmDriver'}
    registered = set(re.findall(r'\{\s*"([A-Za-z0-9+\-]{11})"\s*,\s*Lib::Driver', source))
    if not registered:
        raise ValueError('nenhum export Lib::Driver encontrado; arquivo ou formato inesperado')
    return {'importacoes_gnm': len(imports), 'presentes_na_tabela': len(imports & registered),
            'candidatos_nao_encontrados': sorted(imports - registered),
            'ressalva': 'Somente tabela explícita da fonte: outras rotas e stubs não são verificados.'}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('primeiro', type=Path)
    parser.add_argument('segundo', type=Path)
    parser.add_argument('--scripts-bbport', type=Path, required=True)
    parser.add_argument('--tabela-gnm-bbport', type=Path)
    args = parser.parse_args()
    primeiro = extrair(args.primeiro, args.scripts_bbport)
    segundo = extrair(args.segundo, args.scripts_bbport)
    result = comparar(primeiro, segundo)
    if args.tabela_gnm_bbport:
        source = args.tabela_gnm_bbport.read_text('utf-8')
        result['triagem_gnm'] = [gnm_no_codigo(primeiro, source), gnm_no_codigo(segundo, source)]
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
