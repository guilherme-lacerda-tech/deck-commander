Função funcoes(codigo: bytes, base: int) -> list[int]
Analisa instruções PowerPC 32 bits (big-endian) em codigo a partir do endereço virtual base.
Retorna lista ordenada e sem duplicatas contendo base e os alvos válidos de 'bl' relativo.
Uma instrução é 'bl' relativo se: opcode primário (bits 31..26) == 18, AA (bit 1) == 0 e LK (bit 0) == 1.
O campo LI (bits 25..2, 24 bits com sinal) é multiplicado por 4 e somado ao PC da instrução.
Apenas endereços de destino pertencentes ao intervalo [base, base + len(codigo)) são incluídos.
Instruções 'b' (LK=0), 'bla' (AA=1), 'bc' (opcode 16) e alvos fora da região são ignorados.
Lança ValueError se len(codigo) não for múltiplo de 4.
