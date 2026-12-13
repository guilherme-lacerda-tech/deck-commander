import re, math
from dc.deck_comparar_cena import comparar


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def avaliar(stats, metadados):
    m = metadados
    s = stats
    if not isinstance(m, dict) or not isinstance(s, dict):
        raise ValueError('evidência inválida')
    faltam = []
    if m.get('deck_fisico') is not True:
        faltam.append('deck_fisico')
    if not isinstance(m.get('cena'), str) or not m['cena'].strip():
        faltam.append('cena')
    if not isinstance(m.get('build_sha256'), str) or not re.fullmatch('[a-fA-F0-9]{64}', m['build_sha256']):
        faltam.append('build_sha256')
    if not _num(m.get('duracao_s')) or m['duracao_s'] < 60:
        faltam.append('duracao_s')
    if type(s.get('n')) is not int or s['n'] < 100:
        faltam.append('n')
    for k in ('media', 'low1', 'p99_ms'):
        if not _num(s.get(k)) or s[k] <= 0:
            faltam.append(k)
    if faltam:
        return dict(estado='inconclusivo', faltam=faltam)
    faltam = [k for k, ok in [('media', s['media'] >= 60), ('low1', s['low1'] >= 55), ('p99_ms', s['p99_ms'] <= 18.2)] if not ok]
    return dict(estado='reprovado' if faltam else 'aprovado_cena', faltam=faltam)


def avaliar_gate_cena(base, atual):
    if not isinstance(base, dict) or not isinstance(atual, dict):
        raise ValueError('dados inválidos')

    cmp = comparar(base, atual)
    delta_media = cmp['delta_media']
    delta_low1 = cmp['delta_low1']
    delta_p99_ms = cmp['delta_p99_ms']
    regressao = cmp['regressao']

    aprovado = not regressao
    veredito = 'aprovado' if aprovado else 'reprovado'

    return dict(
        regressao=regressao,
        aprovado=aprovado,
        veredito=veredito,
        delta_media=delta_media,
        delta_low1=delta_low1,
        delta_p99_ms=delta_p99_ms
    )
