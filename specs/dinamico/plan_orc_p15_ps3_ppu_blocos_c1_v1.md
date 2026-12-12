Dividir código de máquina PowerPC (PPU/PS3) em blocos básicos.
Assinatura: blocos(codigo: bytes, endereco_inicial: int) -> list[tuple[int, int]]
Líderes de bloco básico:
1. O primeiro endereço (endereco_inicial), se codigo não for vazio.
2. Instruções imediatamente após qualquer desvio (b, ba, bl, bla, bc, bca, bcl, bcla, blr, blrl, bctr, bctrl).
3. Alvos de desvios relativos internos (AA=0) dentro do intervalo do código.
Regras:
- Instruções possuem 4 bytes em formato big-endian (>I).
- Desvios absolutos (AA=1) ou com alvo fora do buffer não tornam o alvo um líder.
- Retorna lista de tuplas (inicio, fim_exclusivo) ordenada ascendentemente.
