Especificação do módulo `dc.ps4.ajuste_deck`:

- Assinatura: `recomendar(log: str, nivel: str, fps_medio: float | None = None) -> dict`
- Níveis válidos (do mais pesado ao mais leve): `'medio'`, `'baixo'`, `'minimo'`.
- Retorno: `{'nivel': str | None, 'motivo': str}`.
- Regras de decisão em ordem:
  1. `nivel` não pertence a `['medio', 'baixo', 'minimo']` => lança `ValueError`.
  2. Se `log` contém linha com `'Texture cache: memory pressure'` e `'critical'` (case-insensitive), ou contém `'VK_ERROR_OUT_OF_DEVICE_MEMORY'` => baixar 1 nível com motivo contendo `'memoria'`.
  3. Senão, se `fps_medio is not None` e `fps_medio < 25` => baixar 1 nível com motivo contendo `'fps'`.
  4. Senão => manter nível atual (`nivel`) com motivo `'ok'`.
- Ao baixar estando em `'minimo'`, `'nivel'` retornado é `None` e `'motivo'` deve conter `'sem nivel'`.
