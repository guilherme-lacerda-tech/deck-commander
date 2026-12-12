"""Inspeção somente de leitura de SELF acessível usando o parser do bbport.

Não prepara imagens executáveis, modifica jogos nem altera verificações do runtime.
Use apenas scripts de uma instalação confiável do bbport.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path


def inspecionar(eboot: Path, scripts: Path) -> dict:
    sys.path.insert(0, str(scripts.resolve()))
    try:
        import prepare
        source = eboot.read_bytes()
        elf, header, ph, segments, missing = prepare.parse_self(source)
        loads = [p for p in ph if p['type'] in (1, 0x61000010)]
        dp = next(p for p in ph if p['type'] == 2)
        dynamic = []
        for pos in range(dp['offset'], dp['offset'] + dp['filesz'], 16):
            tag, value = prepare.unpack('<QQ', elf, pos)
            if tag == 0:
                break
            dynamic.append((tag, value))
        tags = dict(dynamic)
        lib = next(p for p in ph if p['type'] == 0x61000000)
        blob = prepare.span(elf, lib['offset'], lib['filesz'])
        strings = prepare.span(blob, tags[0x61000035], tags[0x61000037])
        syms = prepare.span(blob, tags[0x61000039], tags[0x6100003f])
        if len(syms) % 24:
            raise ValueError('tabela de símbolos inválida')
        symbols = []
        for pos in range(0, len(syms), 24):
            name, _, _, section, _, _ = prepare.unpack('<IBBHQQ', syms, pos)
            symbols.append((strings[name:strings.index(0, name)].decode('ascii'), section))
        counts, imported = collections.Counter(), set()
        for offset_tag, size_tag in ((0x61000029, 0x6100002d), (0x6100002f, 0x61000031)):
            table = prepare.span(blob, tags[offset_tag], tags[size_tag])
            if len(table) % 24:
                raise ValueError('tabela de relocação inválida')
            for pos in range(0, len(table), 24):
                _, info, _ = prepare.unpack('<QQq', table, pos)
                kind, sym = info & 0xffffffff, info >> 32
                counts[kind] += 1
                if kind in (1, 6, 7) and not symbols[sym][1]:
                    imported.add(symbols[sym][0])
        scopes = collections.Counter('#'.join(name.split('#')[1:]) for name in imported)
        return {'schema': 'dc.ps4.inspecao-bbport.v1', 'sha256': hashlib.sha256(source).hexdigest(),
                'bytes': len(source), 'entry': hex(header[4]), 'segmentos_carga': len(loads),
                'metadata_indisponivel': len(missing), 'relocacoes': dict(counts),
                'importacoes_unicas': len(imported), 'escopos': dict(scopes),
                'executado': False, 'compatibilidade_comprovada': False}
    finally:
        sys.path.pop(0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('eboot', type=Path)
    parser.add_argument('--scripts-bbport', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(inspecionar(args.eboot, args.scripts_bbport), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
