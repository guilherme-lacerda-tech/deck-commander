Função `converter_gtf_para_dds(origem, destino, texture_id=None)` converte GTF PS3 para DDS.
Se `texture_id` não especificado, converte a primeira textura.
Se `texture_id` especificado, converte apenas a textura com aquele ID.
GTF válido com múltiplas texturas deve permitir seleção por ID.
DDS resultante tem magic DDS, dimensões 4x4, fourcc DXT1, payload idêntico ao bloco da textura.
