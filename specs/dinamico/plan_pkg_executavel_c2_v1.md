Módulo dc.pkg_executavel: funções entropia(dados: bytes) -> float e classificar(plataforma: str, cabecalho: bytes, amostras: list[bytes]) -> dict.
entropia: retorna entropia de Shannon em bits/byte; 0.0 para bytes vazios.
classificar: plataforma deve ser 'ps3' ou 'ps4' (ValueError caso contrário). Formato pelos 4 primeiros bytes do cabecalho:
  b'\x7fELF' -> 'elf' (qualquer plataforma);
  ps4 com b'\x4f\x15\x3d\x1d' -> 'self';
  ps3 com b'SCE\x00' -> 'self';
  outro -> 'desconhecido'.
Legibilidade: 'desconhecido' -> 'indeterminado'; 'elf' -> 'claro'; 'self' -> considera apenas amostras com len >= 4096:
  nenhuma -> 'indeterminado'; alguma com entropia < 7.5 -> 'claro'; todas com entropia >= 7.9 -> 'cifrado'; senão 'indeterminado'.
