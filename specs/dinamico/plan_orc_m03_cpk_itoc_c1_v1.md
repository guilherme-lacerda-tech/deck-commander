dc.cpk_itoc.listar(caminho) -> list[dict]
Lê arquivo CPK, localiza pacote ITOC via cabeçalho (magic 'CPK ', offset 512).
ITOC contém tabela UTF com duas colunas blob (DataL, DataH) que armazenam sub-tabelas UTF.
Sub-tabela lo: colunas ID(u16), FileSize(u16), ExtractSize(u16). Sub-tabela hi: ID(u16), FileSize(u32), ExtractSize(u32).
Mescla registros das duas sub-tabelas por ID; ValueError se ID duplicado.
Calcula offset inicial = ContentOffset (1024) alinhado a Align (16); cada arquivo alinha offset seguinte.
Retorna lista ordenada por ID: {'nome': '%04d'%ID, 'offset', 'tamanho': FileSize, 'tamanho_extraido': ExtractSize}.
ValueError se arquivo truncado, magic inválido, offsets fora do limite ou estrutura UTF corrompida.
Formato CPK: magic(4)+pad(4)+size_le(8)+payload. UTF: magic(4)+5*u32+u16cols+u16width+u32rows+schema+rdata+strings+data.
Schema: por coluna u8(0x50|tipo)+u32(name_off). Tipo 11=blob: rdata=u32(data_off)+u32(len), payload em data.
Tipos numéricos big-endian: 2=H, 4=I, 6=Q.
