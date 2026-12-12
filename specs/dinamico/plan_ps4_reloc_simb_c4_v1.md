Módulo: dc.ps4.relocar
Função: aplicar(imagem: bytearray, base: int, relocs: list[dict], resolver) -> int

Requisitos:
- Validação atômica prévia: nenhuma alteração na imagem deve ser realizada se houver qualquer erro.
- Erros de tipo/offset: lança ValueError se o tipo não for (1, 6, 7, 8) (mensagem contendo o tipo) ou se offset < 0 ou offset + 8 > len(imagem).
- Erros de símbolos: lança LookupError listando os nomes de TODOS os símbolos não resolvidos (quando resolver retorna None ou falha) para os tipos 1, 6 e 7.
- Aplicação de relocalizações (grava u64 little-endian mascarado em 64 bits):
  * Tipo 8 (RELATIVE): grava base + addend.
  * Tipo 1 (R_X86_64_64): grava S + addend (onde S = resolver(simbolo)).
  * Tipo 6 (GLOB_DAT) e Tipo 7 (JUMP_SLOT): grava S (addend ignorado).
- Retorno: quantidade de relocalizações aplicadas com sucesso.
