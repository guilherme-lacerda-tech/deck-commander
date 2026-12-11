Especificação do módulo `dc.acervo_ps`:
- `formato(caminhos: list[str]) -> dict | None`: compara caminhos insensível a maiúsculas (usando '/').
  (a) `X/eboot.bin` e `X/sce_sys/param.sfo` com mesmo X (X='' se na raiz) => `{'console': 'ps4', 'formato': 'ps4_pasta', 'raiz': X}`.
  (b) `X/PS3_GAME/USRDIR/EBOOT.BIN` => `{'console': 'ps3', 'formato': 'ps3_pasta', 'raiz': X}` (X='' se na raiz).
  (c) `.pkg`: 'cusa' => ps4_pkg; 'npub'/'npeb'/'bles'/'bces'/'blus'/'bcus' => ps3_pkg; senão None. raiz = 1º .pkg em ordem alfabética.
  (d) `.iso` com 'ps3'/'bles'/'blus'/'bces'/'bcus' no caminho => `{'console': 'ps3', 'formato': 'ps3_iso', 'raiz': caminho}`. Senão None.
- `estado_port(formato: str | None, integro: bool) -> str`: se `not integro` => `'integridade_falhou'`; `None` => `'aguardando_analise'`; `'ps4_pasta'` ou `'ps3_pasta'` => `'aguardando_analise_port'`; `'ps3_iso'` => `'aguardando_extracao'`; final `'_pkg'` => `'aguardando_componentes'`; qualquer outro texto lança `ValueError`.
- `conferir(esperado: dict[str, str], atual: dict[str, str]) -> dict`: compara mapas caminho->sha256. Retorna `{'ok': bool, 'faltando': sorted list, 'divergentes': sorted list, 'extras': sorted list}` (`ok` True sss todas as três listas vazias).
