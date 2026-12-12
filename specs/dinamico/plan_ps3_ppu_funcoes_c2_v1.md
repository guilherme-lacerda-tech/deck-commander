Especificação: funcoes(codigo: bytes, base: int) -> list[int] no módulo dc.ps3.ppu_funcoes.

Descoberta de inícios de função em código PPU (PowerPC big-endian 32-bit instructions).
- Se len(codigo) % 4 != 0: lança ValueError.
- Instrução 'bl' relativa: opcode 18 (bits 31-26), AA=0 (bit 1), LK=1 (bit 0).
- Deslocamento LI (bits 25-2): 24 bits com sinal, multiplicado por 4 (<< 2), somado ao PC (endereço da instrução).
- Ignora: 'b' (LK=0), 'bla' (AA=1), 'bc', 'blr'/'bclr' e alvos fora do intervalo [base, base + len(codigo)).
- Retorna lista ordenada sem duplicatas contendo 'base' e todos os alvos válidos de 'bl' no intervalo.
