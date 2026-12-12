Módulo dc.stfs_multibloco
Função listar(fonte: Union[str, Path, IO[bytes]]) -> List[Dict[str, Any]]
Retorna lista de dicionários com chaves: 'nome' (str), 'diretorio' (bool), 'tamanho' (int), 'bloco' (int)
Levanta ValueError se houver ciclo na estrutura ou dados truncados
Tamanho de bloco fixo: 4096 bytes
