Implementar `codificar_rgba_bc3(data: bytes, w: int, h: int) -> bytes` em `dc/gtf_dds.py`.
Entrada: bytes RGBA (4 bytes/pixel) em ordem de linha, largura `w`, altura `h`.
Saída: bytes DXT3 (BC3) de 16 bytes (4x4), com alpha_0/alpha_1 nos bytes 0-1 e índice 1 no byte 2.
Requisito: alpha_0=255, alpha_1=0, índice 1 no byte 2; bytes 3-15 contêm o índice de cor (1) repetido.
Verificar que `converter` ainda funciona para formatos DXT1/3/5 e ARGB8.
Verificar que `test_gtf_mips` e `test_gtf_argb_pitch` continuam passando.
