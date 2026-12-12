O módulo dc.ps2_gs_swizzle exporta a função deswizzle(data: bytes, width: int, height: int, fmt: str) -> bytes.
A função converte dados de textura do formato swizzled do GS do PS2 para ordem linear (row-major).
Formatos suportados:
  - PSMCT32: 32 bits por pixel (4 bytes). Dimensões múltiplas de 64x32.
  - PSMT8: 8 bits por pixel (1 byte).
  - PSMT4: 4 bits por pixel (0.5 byte).
A função deve levantar ValueError para formato não suportado ou dados de tamanho incompatível.
