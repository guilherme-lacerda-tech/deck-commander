Módulo dc.pkg_executavel para análise de formato e legibilidade de executáveis PS3/PS4.
Funções:
- entropia(dados: bytes) -> float: Entropia de Shannon em bits por byte [0.0, 8.0]. Retorna 0.0 se vazio.
- classificar(plataforma: str, cabecalho: bytes, amostras: list[bytes]) -> dict[str, str]:
  Retorna dict {'formato': str, 'legivel': str}.
  Lança ValueError se plataforma não for 'ps3' nem 'ps4'.
  formato (pêlo prefixo de 4 bytes do cabecalho):
  - b'\x7fELF' -> 'elf'
  - b'\x4f\x15\x3d\x1d' na 'ps4' ou b'SCE\x00' na 'ps3' -> 'self'
  - caso contrário -> 'desconhecido'
  legivel:
  - 'desconhecido' -> 'indeterminado'; 'elf' -> 'claro'
  - 'self': considera apenas amostras com len >= 4096. Sem amostras válidas -> 'indeterminado'.
    Se alguma amostra válida tem entropia < 7.5 -> 'claro'; se todas têm >= 7.9 -> 'cifrado'; senão -> 'indeterminado'.
