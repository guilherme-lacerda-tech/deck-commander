"""Localiza candidatos a guardas do bbport em SELF/ELF PS4 acessível.

Usa o parser e as assinaturas da instalação bbport fornecida. Uma assinatura
única é apenas um candidato: sem validação de fluxo ela nunca autoriza patch.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


def localizar(elf: bytes, headers: list[dict], assinatura: bytes) -> list[int]:
    """Procura em trechos executáveis completos; inclui sobreposições."""
    if not assinatura:
        raise ValueError('assinatura vazia')
    encontrados = set()
    for p in headers:
        if p['type'] != 1 or not p['flags'] & 1:
            continue
        inicio, tamanho = p['offset'], p['filesz']
        if inicio < 0 or tamanho < 0 or inicio + tamanho > len(elf):
            raise ValueError('segmento fora dos limites')
        pos, limite = inicio, inicio + tamanho
        while True:
            pos = elf.find(assinatura, pos, limite)
            if pos < 0:
                break
            encontrados.add(p['vaddr'] + pos - inicio)
            pos += 1
    return sorted(encontrados)


def inspecionar(arquivo: Path, scripts: Path) -> dict:
    sys.path.insert(0, str(scripts.resolve()))
    try:
        import prepare
        import crash_guards as guards
        source = arquivo.read_bytes()
        elf, _, headers, _, missing = prepare.parse_self(source)
        signatures = (
            ('event_case', guards.EVENT_CASE, guards.EVENT_CASE_BYTES),
            ('lod_claim', guards.LOD_CLAIM, guards.LOD_CLAIM_BYTES),
        )
        rows = []
        for name, original, signature in signatures:
            matches = localizar(elf, headers, signature)
            rows.append({'nome': name, 'endereco_109': hex(original),
                         'candidatos': [hex(x) for x in matches],
                         'unico': len(matches) == 1, 'bytes_assinatura': len(signature),
                         'validado_para_patch': False})
        return {'schema': 'dc.bbport-assinaturas.v1',
                'arquivo_sha256': hashlib.sha256(source).hexdigest(),
                'metadata_indisponivel': len(missing), 'assinaturas': rows,
                'jogo_executado': False, 'patch_aplicado': False}
    finally:
        sys.path.pop(0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('eboot', type=Path)
    parser.add_argument('--scripts-bbport', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(inspecionar(args.eboot, args.scripts_bbport), indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
