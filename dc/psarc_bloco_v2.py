import zlib

def decodificar(dados: bytes, esperado: int, compressao: str) -> bytes:
    if len(dados) == esperado:
        return dados
    if compressao == 'zlib':
        obj = zlib.decompressobj()
        try:
            result = obj.decompress(dados, esperado + 1)
            if not (obj.unused_data == b'' and obj.unconsumed_tail == b'' and obj.eof):
                raise ValueError("Decompressão inválida")
            if len(result) != esperado:
                raise ValueError("Tamanho incorreto")
            return result
        except zlib.error as e:
            raise ValueError(str(e))
    raise ValueError(f"Método desconhecido: {compressao}")
