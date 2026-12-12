Módulo dc.cpk_itoc com função listar(caminho: str) -> List[Dict].
Lê arquivo CPK binário: valida magic 'CPK ', extrai payload UTF do cabeçalho.
Localiza ITOC via ItocOffset, valida magic 'ITOC', parseia UTF com blobs DataL/DataH.
DataL: UTF com colunas ID(H), FileSize(H), ExtractSize(H). DataH: ID(H), FileSize(I), ExtractSize(I).
Mescla entradas por ID único (erro se duplicado), ordena por ID ascendente.
Calcula offset base alinhado: ceil(ContentOffset/Align)*Align.
Cada entrada: nome=ID zero-padded 4 dígitos, offset=atual, tamanho=FileSize, tamanho_extraido=ExtractSize.
Avança offset por ceil(FileSize/Align)*Align.
Erros ValueError: arquivo truncado, magic inválido, UTF corrompido, campos obrigatórios ausentes, ID duplicado.
