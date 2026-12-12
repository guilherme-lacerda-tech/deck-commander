"""Examina contexto estrutural de candidatos dos guardas bbport, somente leitura.

O resultado é evidência para engenharia, não prova de equivalência semântica,
nem gera ou aplica patches. São necessários logs reais para validar o fluxo.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

from dc.ps4.bbport_assinaturas import localizar


def _arquivo_offset(headers: list[dict], endereco: int, tamanho: int) -> int:
    for p in headers:
        if (p['type'] == 1 and p['flags'] & 1 and p['vaddr'] <= endereco
                and endereco + tamanho <= p['vaddr'] + p['filesz']):
            return p['offset'] + endereco - p['vaddr']
    raise ValueError('endereço fora de segmento executável')


def verificar_evento(elf: bytes, headers: list[dict], local: int) -> dict:
    # Em 1.09, o caso desconhecido está 24 bytes antes do bloco assinado.
    alvo = local - 24
    try:
        pos = _arquivo_offset(headers, alvo, 8)
        bloco = elf[pos:pos + 8]
        achou = len(bloco) == 8 and bloco[:4] == b'\x45\x31\xe4\xe9'
        destino = alvo + 8 + struct.unpack_from('<i', bloco, 4)[0] if achou else None
        if destino is not None:
            _arquivo_offset(headers, destino, 1)
    except (ValueError, struct.error):
        return {'formato_esperado': False, 'destino_no_codigo': False}
    return {'formato_esperado': achou, 'destino_no_codigo': destino is not None,
            'candidato_desconhecido': hex(alvo) if achou else None,
            'destino_desconhecido': hex(destino) if destino is not None else None}


def verificar_lod(elf: bytes, headers: list[dict], local: int, assinatura: bytes) -> dict:
    # O único JE rel32 da assinatura salta para o caminho "todos cheios".
    marcadores = [i for i in range(len(assinatura) - 5) if assinatura[i:i+2] == b'\x0f\x84']
    if len(marcadores) != 1:
        raise ValueError('assinatura LOD inesperada')
    i = marcadores[0]
    destino = local + i + 6 + struct.unpack_from('<i', assinatura, i + 2)[0]
    try:
        pos = _arquivo_offset(headers, destino, 4)
        _arquivo_offset(headers, local + len(assinatura), 1)
        # Upstream: mov rax, [r8] no prólogo do epílogo de proteção de pilha.
        epilogo = elf[pos:pos + 3] == b'\x49\x8b\x00'
    except ValueError:
        return {'destinos_no_codigo': False, 'epilogo_esperado': False}
    return {'destinos_no_codigo': True, 'epilogo_esperado': epilogo,
            'candidato_todos_cheios': hex(destino),
            'candidato_continuacao': hex(local + len(assinatura))}


def analisar(arquivo: Path, scripts: Path) -> dict:
    sys.path.insert(0, str(scripts.resolve()))
    try:
        import prepare
        import crash_guards as guards
        source = arquivo.read_bytes()
        elf, _, headers, _, missing = prepare.parse_self(source)
        resultados = {}
        for nome, assinatura in (('event_case', guards.EVENT_CASE_BYTES),
                                 ('lod_claim', guards.LOD_CLAIM_BYTES)):
            matches = localizar(elf, headers, assinatura)
            entrada = {'candidatos': [hex(x) for x in matches], 'contexto': None}
            if len(matches) == 1:
                entrada['contexto'] = (verificar_evento(elf, headers, matches[0]) if nome == 'event_case'
                                        else verificar_lod(elf, headers, matches[0], assinatura))
            resultados[nome] = entrada
        return {'schema': 'dc.bbport-fluxo.v1', 'sha256': hashlib.sha256(source).hexdigest(),
                'metadata_indisponivel': len(missing), 'candidatos': resultados,
                'equivalencia_comprovada': False, 'patch_aplicado': False, 'jogo_executado': False}
    finally:
        sys.path.pop(0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('eboot', type=Path)
    parser.add_argument('--scripts-bbport', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(analisar(args.eboot, args.scripts_bbport), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
