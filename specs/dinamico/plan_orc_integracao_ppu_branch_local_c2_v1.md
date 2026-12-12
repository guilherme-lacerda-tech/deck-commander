Função executar_programa(codigo: bytes, regs: list[int], memoria: bytes, limite: int=4096) -> dict.
Validações: código bytes não vazio e múltiplo de 4; limite em 1..4096; regs com 32 inteiros 0..2**64-1; memória bytes até 65536 bytes.
Executa instruções PPU (opcodes 14,15,24,25,26,27,32,36,18) sequencialmente até PC >= len(codigo) ou steps >= limite.
Branch (opcode 18): imediato de 26 bits com sinal, offset em bytes relativo ao endereço da instrução (pc-4); alvo deve estar em [0, len(codigo)) e alinhado a 4, senão ValueError("branch inválido").
Limite de passos: cada instrução incrementa steps; se steps >= limite no topo do laço, ValueError("limite excedido").
Retorna dict com chaves regs (list[int]), memoria (bytes), pc (int), passos (int).
