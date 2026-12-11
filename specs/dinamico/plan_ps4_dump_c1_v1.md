Função principal: classificar(cabecalhos: dict[str, bytes], tamanhos: dict[str, int]) -> dict[str, object]
- Entradas:
  - cabecalhos: mapeamento de caminhos relativos POSIX para os primeiros bytes (até 64 bytes) dos arquivos
  - tamanhos: mapeamento de caminhos relativos POSIX para o tamanho inteiro dos arquivos
- Saída:
  - dicionário com chaves:
    - 'estado': string ('decifrado' | 'cifrado' | 'incompleto')
    - 'faltando': lista ordenada de strings (caminhos relativos)
    - 'eboot': string ('elf' | 'self' | 'ausente' | 'desconhecido')

Critérios:
- Se 'eboot.bin' não existe ou não tem cabeçalho ELF (b'\x7fELF') e nem SELF (b'\x4f\x15\x3d\x1d'), então:
  - estado = 'cifrado'
  - eboot = 'desconhecido'
  - faltando = lista com caminhos faltantes, ordenada alfabeticamente
- Se 'eboot.bin' tem cabeçalho ELF (b'\x7fELF') e 'param.sfo' existe:
  - estado = 'decifrado'
  - eboot = 'elf'
  - faltando = []
- Se 'eboot.bin' tem cabeçalho SELF (b'\x4f\x15\x3d\x1d') e 'param.sfo' existe:
  - estado = 'decifrado'
  - eboot = 'self'
  - faltando = []
- Se 'eboot.bin' não existe ou não tem cabeçalho válido, mas 'param.sfo' existe:
  - estado = 'incompleto'
  - eboot = 'ausente'
  - faltando = ['eboot.bin']
- Se 'param.sfo' não existe:
  - estado = 'incompleto'
  - eboot = 'desconhecido'
  - faltando = ['sce_sys/param.sfo']

Casos limite:
- Se 'eboot.bin' é menor que 4 bytes, assume-se que não tem cabeçalho válido
- Se 'sce_module/' existe, mas não é obrigatório, não afeta o resultado
- Se 'eboot.bin' tem cabeçalho ELF e SELF ao mesmo tempo (não deve ocorrer na prática), prioridade: ELF

Critérios já atendidos:
- O teste deve falhar com implementação atual e passar com a correta
