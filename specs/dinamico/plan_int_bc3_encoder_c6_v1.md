Implementar `codificar_rgba_bc3(data: bytes, largura: int, altura: int) -> bytes` em `dc/gtf_dds.py`.
Entrada: bytes RGBA (4 bytes/pixel) em ordem row-major. Saída: bytes BC3 (16 bytes por bloco 4x4).
Formato BC3: bytes 0-1 = alpha (A0, A1), bytes 2-7 = RGB (R0, G0, B0, R1, G1, B1), bytes 8-15 = alpha bits (16 bits, 1 byte/pixel).
Para cada bloco 4x4: calcular A0/A1 como min/max de alpha; R0/G0/B0/R1/G1/B1 como min/max de RGB.
Alpha bits: 1 se alpha == A1, 0 se alpha == A0, 1 se alpha > A0 (ou se A0==A1, sempre 1).
Verificar: 8x4 gera 32 bytes; endpoints alpha corretos por bloco; bits alpha corretos.
Verificar: 4x4 gera 16 bytes; endpoints alpha corretos; bits alpha corretos.
Verificar: 8x4 com alpha variável gera endpoints corretos por bloco.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha uniforme gera bits alpha corretos.
Verificar: 4x4 com alpha uniforme gera bits alpha corretos.
Verificar: 8x4 com alpha u
