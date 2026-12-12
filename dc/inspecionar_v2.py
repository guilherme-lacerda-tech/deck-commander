import argparse
import importlib
import json
from dc.inspecao_rota_v2 import rota


def inspecionar_cpk(arquivo):
    from dc.cpk_toc import listar
    arquivos = listar(arquivo)
    if arquivos is None:
        return None
    arquivos = [dict(a) if isinstance(a, dict) else a for a in arquivos]
    return {'total_arquivos': len(arquivos), 'arquivos': arquivos}


def _rota(formatos):
    # A versão publicada da tabela não prioriza PS3/PS2 de modo consistente
    # e encaminha ISO genérica para SYSTEM.CNF. Normalizar aqui, sem editá-la.
    ids = {f['id'] if isinstance(f, dict) else f for f in formatos}
    if ids & {'ps3_disc_candidate', 'ps3_disco'}:
        return ('dc.ps3_disco', 'info')
    if 'ps4_pkg' in ids:
        return ('dc.ps4_pkg', 'listar')
    if 'npdrm_pkg' in ids:
        return ('dc.ps3_pkg', 'listar') if any(
            isinstance(f, dict) and f['id'] == 'npdrm_pkg' and f.get('campos', {}).get('pkg_type') == 1
            for f in formatos
        ) else None
    if 'ps2_iso' in ids:
        return ('dc.iso9660_leitor', 'ler_system_cnf')
    if 'iso9660' in ids:
        return ('dc.iso_pvd', 'resumir')
    aliases = {
        'stfs_live': 'live',
        'stfs_pirs': 'pi_rs',
        'glb': 'gltf',
        'elf32_be': 'elf32',
        'elf32_le': 'elf32',
        'elf64_be': 'elf64',
        'elf64_le': 'elf64',
    }
    normalized = [
        dict(f, id=aliases.get(f['id'], f['id'])) if isinstance(f, dict) else aliases.get(f, f)
        for f in formatos
    ]
    return rota(normalized)


def main(argv=None, *, identificar=None, importar=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('arquivo')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    result = {'arquivo': args.arquivo, 'formatos': []}

    def finish(code, **extra):
        print(json.dumps(dict(result, **extra), ensure_ascii=False))
        return code

    try:
        if identificar is None:
            from dc.receitas_formato import identificar
        if importar is None:
            importar = importlib.import_module
        result['formatos'] = identificar(args.arquivo)
        route = _rota(result['formatos'])
        if route is None:
            return finish(3, erro='Sem leitor compatível')
        module, func = route
        try:
            fn = getattr(importar(module), func)
        except (ImportError, AttributeError) as e:
            return finish(3, erro=str(e))
        if not callable(fn):
            return finish(3, erro='Leitor indisponível')
        summary = fn(args.arquivo)
        if isinstance(summary, list):
            summary = dict(total=len(summary), entradas=summary[:100])
        return finish(0, leitor=module + '.' + func, resumo=summary)
    except (ValueError, OSError) as e:
        return finish(2, erro=str(e))


if __name__ == '__main__':
    raise SystemExit(main())
