Módulo: dc/deck_gate_cena.py
Nova função: avaliar_gate_cena(base: dict, atual: dict) -> dict
Usa deck_comparar_cena.comparar para obter deltas relativos e absolutos.
Critério de regressão: media ou low1 de atual < 98% do base (delta_rel < -0.02) ou p99_ms de atual > 102% do base (delta_rel > 0.02).
Retorna: regressao (bool), aprovado (bool), veredito ('reprovado'|'aprovado'), delta_media, delta_low1, delta_p99_ms (absolutos: atual - base).
Mantém avaliar inalterada; test_gate existente deve continuar passando.
