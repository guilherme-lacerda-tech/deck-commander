Módulo dc.bc3_encoder
Função bloco(data: bytes) -> bytes: codifica bloco de 64 bytes em 16 bytes; requer len(data)==64; retorna bytes de comprimento 16; os dois primeiros bytes de saída igualam os dois primeiros de entrada; bytes 2-7 (little-endian) formam máscara com bits em posições 3*i para i em 8..15.
Função imagem(data: bytes, w: int, h: int) -> bytes: codifica imagem w*h pixels (4 canais) em 16 bytes; requer len(data)==w*h*4; levanta ValueError se data vazio.
