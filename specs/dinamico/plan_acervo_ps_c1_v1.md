Módulo dc.acervo_ps para classificação de acervo PS3/PS4 e controle do fluxo do Commander.

Funções:
- formato(caminhos: list[str]) -> dict | None: classifica lista de caminhos relativos (case-insensitive, delimitador '/'). Retorna {'console': str, 'formato': str, 'raiz': str} ou None.
  Regras em ordem:
  (a) 'X/eboot.bin' e 'X/sce_sys/param.sfo' com mesmo prefixo X => console 'ps4', formato 'ps4_pasta', raiz X (' ' se raiz).
  (b) 'X/PS3_GAME/USRDIR/EBOOT.BIN' => console 'ps3', formato 'ps3_pasta', raiz X (' ' se raiz).
  (c) Arquivos .pkg: 'cusa' no nome => 'ps4'; 'npub'/'npeb'/'bles'/'bces'/'blus'/'bcus' => 'ps3'; senão None. formato '<console>_pkg', raiz = 1º .pkg em ordem alfabética.
  (d) Arquivo .iso com 'ps3' ou 'bles'/'blus'/'bces'/'bcus' no caminho => console 'ps3', formato 'ps3_iso', raiz = caminho do .iso.
- estado_port(formato: str | None, integro: bool) -> str: mapeia integridade e formato para estado do fluxo ('integridade_falhou', 'aguardando_analise', 'aguardando_analise_port', 'aguardando_extracao', 'aguardando_componentes'). Gera ValueError para formato inválido.
- conferir(esperado: dict[str, str], atual: dict[str, str]) -> dict: compara mapas caminho->sha256 e devolve dict com 'ok': bool e listas ordenadas 'faltando', 'divergentes', 'extras'.
