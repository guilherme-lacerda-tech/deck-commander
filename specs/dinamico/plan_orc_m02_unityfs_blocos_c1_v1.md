Função `resumir(caminho)` lê arquivo UnityFS e retorna dicionário com:  
- `suportado`: bool, True se versão 6 ou 7;  
- `versao`: int, versão detectada;  
- `blocos`: lista de blocos com `tamanho`, `comprimido`, `compressao`;  
- `arquivos`: lista de arquivos com `nome`, `offset`, `tamanho`.  
Se arquivo comprimido ou inválido, `suportado=False`, `blocos=None`, lança `ValueError`.
