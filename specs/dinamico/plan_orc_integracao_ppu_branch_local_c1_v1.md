O módulo dc.ps3_ppu_programa_local deve implementar a instrução branch (opcode 18, formato B) em executar_programa.
Campos: LI (24 bits, sinal), AA (bit 30), LK (bit 31). Alvo: se AA=0, pc_instrução + (LI<<2); se AA=1, LI<<2.
Se LK=1, LR recebe pc_atual (próxima instrução); LR não está em regs, ignorar sem erro.
Branch atualiza pc para alvo; não altera registradores gerais. Conta como passo.
Se alvo fora de [0, len(codigo)), ValueError("desvio fora dos limites").
Manter validações: código bytes não vazio, múltiplo de 4, limite 1..4096, regs 32 inteiros 0..2**64-1, memória bytes até 65536.
