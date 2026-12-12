from pathlib import Path
import json

from dc import receitas_calculo
import re

MAX_HEADER_BYTES = 0x10800  # setor 32 XDVDFS + setor de 2048 bytes
PASTA_PADRAO = Path(__file__).parent.parent / 'config' / 'receitas_formato'

def validar(r: dict) -> dict:
    if not isinstance(r, dict) or set(r) != {'id', 'minimum', 'signatures', 'fields'}             or not isinstance(r['id'], str) or not re.fullmatch(r'[a-z0-9_]{1,40}', r['id']):
        raise ValueError('schema/id')
    m = r['minimum']; sigs = r['signatures']; fields = r['fields']
    if type(m) != int or not 1 <= m <= MAX_HEADER_BYTES or not isinstance(sigs, list) or not 1 <= len(sigs) <= 4 or not isinstance(fields, list) or not 1 <= len(fields) <= 32:
        raise ValueError('bounds')
    names = set()
    for sig in sigs:
        if not isinstance(sig, dict) or set(sig) != {'offset', 'hex'} or type(sig['offset']) != int or not isinstance(sig['hex'], str) or not re.fullmatch(r'(?:[0-9a-fA-F]{2}){1,64}', sig['hex']) or not 0 <= sig['offset'] <= m - len(bytes.fromhex(sig['hex'])):
            raise ValueError('signature')
    for f in fields:
        if not isinstance(f, dict) or set(f) != {'name', 'offset', 'length', 'encoding'}:
            raise ValueError('field schema')
        n, o, l, e = (f[k] for k in ('name', 'offset', 'length', 'encoding'))
        if not isinstance(n, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,39}', n) or n in names or type(o) != int or type(l) != int or not 1 <= l <= 256 or not 0 <= o <= m - l or e not in ('ascii', 'utf16be', 'uintle', 'uintbe') or (e == 'ascii' and l > 128) or (e == 'utf16be' and l % 2 != 0) or (e in ('uintle', 'uintbe') and l > 8):
            raise ValueError('field bounds')
        names.add(n)
    return r

def ler(r: dict, dados: bytes) -> dict | None:
    validar(r)
    if len(dados) < r['minimum']:
        return None
    for s in r['signatures']:
        b = bytes.fromhex(s['hex']); o = s['offset']
        if dados[o:o+len(b)] != b:
            return None
    result = {}
    for f in r['fields']:
        b = dados[f['offset']:f['offset']+f['length']]; e = f['encoding']
        if e in ('ascii', 'utf16be'):
            result[f['name']] = b.decode('utf-16-be' if e == 'utf16be' else 'ascii', 'replace').split('\0', 1)[0].strip()
        else:
            result[f['name']] = int.from_bytes(b, 'little' if e == 'uintle' else 'big')
    return result

def carregar(pasta: Path | None = None) -> list[dict]:
    pasta = pasta or PASTA_PADRAO
    receitas = []
    for arquivo in pasta.glob('*.json'):
        if arquivo.name == 'MANIFESTO_BASELINE.json':
            continue
        with arquivo.open('r', encoding='utf-8') as f:
            r = json.load(f)
            if 'expressions' in r:  # receita de cálculo: carregada por carregar_calculos()
                continue
            validar(r)
            if r['id'] in [r['id'] for r in receitas]:
                raise ValueError(f'ID duplicado: {r["id"]}')
            receitas.append(r)
    return sorted(receitas, key=lambda r: r['id'])

def identificar(alvo: bytes | str | Path, receitas=None, max_bytes=None) -> list[dict]:
    receitas = carregar() if receitas is None else receitas
    if max_bytes is None:
        max_bytes = max([4096] + [r["minimum"] for r in receitas])
    if type(max_bytes) is not int or not 0 <= max_bytes <= MAX_HEADER_BYTES:
        raise ValueError("max_bytes fora do limite")
    if isinstance(alvo, str):
        alvo = Path(alvo)
    if isinstance(alvo, Path):
        with alvo.open('rb') as f:
            dados = f.read(max_bytes)
    else:
        dados = alvo[:max_bytes]
    calculos = carregar_calculos()
    resultados = []
    for r in receitas:
        campos = ler(r, dados)
        if campos is None:
            continue
        for calc_id, leitor in CALCULOS.items():
            if leitor == r['id'] and calc_id in calculos:
                try:
                    campos.update(receitas_calculo.apply(calc_id, calculos[calc_id], dados))
                except (ValueError, IndexError, ZeroDivisionError) as e:
                    campos[f'erro_{calc_id}'] = str(e)
        resultados.append({'id': r['id'], 'campos': campos})
    return sorted(resultados, key=lambda r: r['id'])


# receita de cálculo -> leitor de cabeçalho que ela complementa
CALCULOS = {'nes_layout': 'ines', 'gba_checksum': 'gba', 'nds_arm_layout': 'nds', 'dds_bc1_layout': 'dds',
            'ktx2_level0': 'ktx2', 'glb_chunk0': 'glb', 'pvr3_payload': 'pvr3', 'xex2_table': 'xex2'}


def carregar_calculos(pasta: Path | None = None) -> dict[str, dict]:
    """Receitas de cálculo ({"id","expressions"}) avaliadas pelo avaliador AST seguro de dc.receitas_calculo."""
    pasta = pasta or PASTA_PADRAO
    saida = {}
    for arquivo in sorted(pasta.glob('*.json')):
        r = json.loads(arquivo.read_text(encoding='utf-8'))
        if isinstance(r, dict) and set(r) == {'id', 'expressions'} and r['id'] in receitas_calculo.TASKS:
            saida[r['id']] = r
    return saida

def main(argv=None) -> int:
    import sys
    from json import dumps
    argv = argv or sys.argv[1:]
    resultados = {arquivo: identificar(arquivo) for arquivo in argv}
    print(dumps(resultados, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
