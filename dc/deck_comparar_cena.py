import math


def comparar(a, b):
    """Compara métricas entre duas execuções no Steam Deck."""
    try:
        for k in ('cena', 'hardware', 'config_base'):
            if not a[k] or a[k] != b[k]:
                raise ValueError('identidade divergente')
        k = ('media', 'low1', 'p99_ms')
        x = [a['stats'][i] for i in k]
        y = [b['stats'][i] for i in k]
        if any(type(i) not in (int, float) or not math.isfinite(i) or i <= 0 for i in x + y):
            raise ValueError('stats inválidas')
    except (TypeError, KeyError):
        raise ValueError('dados inválidos') from None
    d = [j - i for i, j in zip(x, y)]
    return dict(
        delta_media=d[0],
        delta_low1=d[1],
        delta_p99_ms=d[2],
        regressao=y[0] < .98 * x[0] or y[1] < .98 * x[1] or y[2] > 1.02 * x[2]
    )


def comparar_cena(port, emulador):
    if not isinstance(port, dict) or not isinstance(emulador, dict):
        raise ValueError("port e emulador devem ser dicionários.")

    def _get(d, *names):
        for n in names:
            if n in d:
                return d[n], True
        return None, False

    def _extract(d):
        stats = d.get('stats') if isinstance(d.get('stats'), dict) else {}
        fps, has_fps = _get(d, 'fps_medio', 'fps', 'media')
        if not has_fps and 'media' in stats:
            fps, has_fps = stats['media'], True
        low, has_low = _get(d, 'low_1pct', 'low1', 'low_1pct_1')
        if not has_low and 'low1' in stats:
            low, has_low = stats['low1'], True
        dur, has_dur = _get(d, 'duracao_s', 'duracao', 'duration_s', 'duration')
        escala, has_escala = _get(d, 'escala', 'scale')
        cena, has_cena = _get(d, 'cena', 'scene')
        hw, has_hw = _get(d, 'hardware')
        cfg, has_cfg = _get(d, 'config_base', 'config')
        return {
            'fps_medio': fps, 'has_fps': has_fps,
            'low_1pct': low, 'has_low': has_low,
            'duracao_s': dur, 'has_dur': has_dur,
            'escala': escala, 'has_escala': has_escala,
            'cena': cena, 'has_cena': has_cena,
            'hardware': hw, 'has_hw': has_hw,
            'config_base': cfg, 'has_cfg': has_cfg,
        }

    p = _extract(port)
    e = _extract(emulador)
    nested = ('stats' in port) or ('stats' in emulador)
    new_id = p['has_hw'] or e['has_hw'] or p['has_cfg'] or e['has_cfg']

    for d, nome in [(p, 'port'), (e, 'emulador')]:
        if not d['has_cena']:
            raise ValueError(f"Chave obrigatória 'cena' ausente em {nome}.")
        if not isinstance(d['cena'], str):
            raise ValueError(f"Tipo ou valor inválido para 'cena' em {nome}.")
        if not d['has_fps']:
            raise ValueError(f"Chave obrigatória 'fps_medio' ausente em {nome}.")
        if not d['has_low']:
            raise ValueError(f"Chave obrigatória 'low_1pct' ausente em {nome}.")
        if not d['has_dur'] and not nested:
            raise ValueError(f"Chave obrigatória 'duracao_s' ausente em {nome}.")
        if not d['has_escala'] and not nested and not new_id:
            raise ValueError(f"Chave obrigatória 'escala' ausente em {nome}.")
        if d['has_escala']:
            x = d['escala']
            if not (isinstance(x, int) and not isinstance(x, bool) and 1 <= x <= 4):
                raise ValueError(f"Tipo ou valor inválido para 'escala' em {nome}.")
        for chave, has in [('fps_medio', d['has_fps']), ('low_1pct', d['has_low']), ('duracao_s', d['has_dur'])]:
            if has:
                x = d[chave]
                if not (isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x))):
                    raise ValueError(f"Tipo ou valor inválido para '{chave}' em {nome}.")

    motivos_invalidos = []
    if p['cena'] != e['cena']:
        motivos_invalidos.append(f"Cenas diferentes: port='{p['cena']}', emulador='{e['cena']}' (cena divergente)")
    if p['has_hw'] or e['has_hw']:
        if not p['has_hw'] or not e['has_hw'] or p['hardware'] != e['hardware']:
            motivos_invalidos.append(f"hardware divergente: port='{p['hardware']}', emulador='{e['hardware']}' (Hardware diferente)")
    if p['has_cfg'] or e['has_cfg']:
        if not p['has_cfg'] or not e['has_cfg'] or p['config_base'] != e['config_base']:
            motivos_invalidos.append(f"config_base divergente: port='{p['config_base']}', emulador='{e['config_base']}' (config_base diferente)")
    if p['has_dur'] and float(p['duracao_s']) < 60:
        motivos_invalidos.append(f"Duração (duracao) do port abaixo de 60s: {p['duracao_s']}s")
    if e['has_dur'] and float(e['duracao_s']) < 60:
        motivos_invalidos.append(f"Duração (duracao) do emulador abaixo de 60s: {e['duracao_s']}s")

    if motivos_invalidos:
        return {'veredito': 'invalido', 'motivos': motivos_invalidos}

    motivos_reprovado = []
    if p['has_escala'] and e['has_escala'] and p['escala'] < e['escala']:
        motivos_reprovado.append(f"Escala (escala) do port ({p['escala']}) menor que a do emulador ({e['escala']})")

    fps_min = min(60.0, float(e['fps_medio'])) - 0.5
    if float(p['fps_medio']) < fps_min - 1e-9:
        motivos_reprovado.append(f"FPS médio (fps_medio) do port ({p['fps_medio']}) abaixo do mínimo ({fps_min})")

    low_min = float(e['low_1pct']) - 2.0
    if float(p['low_1pct']) < low_min - 1e-9:
        motivos_reprovado.append(f"Low 1pct (low_1pct) do port ({p['low_1pct']}) abaixo do mínimo ({low_min})")

    if motivos_reprovado:
        return {'veredito': 'reprovado', 'motivos': motivos_reprovado}

    return {'veredito': 'aprovado', 'motivos': []}
