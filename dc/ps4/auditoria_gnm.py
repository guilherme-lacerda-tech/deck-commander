"""Triagem das importações GNM contra as tabelas de fonte do bbport.

Registros são evidência estática, não provam que os caminhos são executados,
que uma implementação está completa ou que outros resolvedores não existam.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from .comparar_importacoes import extrair

NID = r'[A-Za-z0-9+\-]{11}'
HANDLER = re.compile(r'\{\s*"(' + NID + r')"\s*,\s*Lib::Driver\s*,\s*Fn\((\w+)\)\s*\}')
STUB = re.compile(r'\{\s*"(' + NID + r')"\s*,\s*"([^"]+)"\s*,\s*Lib::Driver\s*,\s*Stub::(\w+)\s*\}')


def tabelas(source: str) -> tuple[dict, dict]:
    handlers = dict(HANDLER.findall(source))
    stubs = {nid: {'nome': name, 'tipo': kind} for nid, name, kind in STUB.findall(source)}
    if not handlers or not stubs:
        raise ValueError('formato da tabela GNM não reconhecido; relatório recusado')
    if handlers.keys() & stubs.keys():
        raise ValueError('NID registrado simultaneamente como handler e stub')
    return handlers, stubs


def auditar(data: dict, source: str) -> dict:
    handlers, stubs = tabelas(source)
    needed = sorted({row[0] for row in data['identidades'] if row[1] == 'libSceGnmDriver'})
    mapped, placeholder, absent = [], [], []
    for nid in needed:
        if nid in handlers:
            mapped.append({'nid': nid, 'funcao': handlers[nid]})
        elif nid in stubs:
            placeholder.append({'nid': nid, **stubs[nid]})
        else:
            absent.append(nid)
    return {'importacoes_gnm': len(needed), 'com_handler': mapped, 'com_stub': placeholder,
            'stub_por_tipo': dict(sorted(Counter(x['tipo'] for x in placeholder).items())),
            'sem_registro_nestas_tabelas': absent,
            'limite': ('A tabela é fonte estática; handler não comprova comportamento, stubs podem ser '
                       'deliberados, outros resolvedores podem existir e uso efetivo depende de execução.')}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('eboot', type=Path)
    parser.add_argument('--scripts-bbport', type=Path, required=True)
    parser.add_argument('--tabela-gnm-bbport', type=Path, required=True)
    args = parser.parse_args()
    result = auditar(extrair(args.eboot, args.scripts_bbport), args.tabela_gnm_bbport.read_text('utf-8'))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
