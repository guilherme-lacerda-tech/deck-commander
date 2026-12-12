Especificação do módulo dc/acervo_ps:

- estado_port(formato: str | None, integro: bool) -> str:
  * Se integro for False, retorna 'integridade_falhou' (independente do formato).
  * Se integro for True:
    - formato is None -> 'aguardando_analise'
    - formato em ('ps4_pasta', 'ps3_pasta') -> 'aguardando_analise_port'
    - formato == 'ps3_iso' -> 'aguardando_extracao'
    - formato que termina com '_pkg' -> 'aguardando_componentes'
    - Qualquer outro formato tipo str (ex: 'xbox_iso') deve lançar ValueError.
- formato(caminhos: list[str]) -> dict | None: classifica pasta/pkg/iso de PS3/PS4.
- conferir(esperado: dict[str, str], atual: dict[str, str]) -> dict: compara mapas caminho->sha256.
