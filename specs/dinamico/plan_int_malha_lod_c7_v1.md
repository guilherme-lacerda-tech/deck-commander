Função `reduzir_malha_deck(mesh, alvo_faces, erro_max)` deve:
- Usar `malha_lod.reduzir` para gerar LOD com no máximo `alvo_faces` faces
- Manter estrutura vertices/faces original
- Levantar ValueError se `alvo_faces` <= 0
- Não mutar mesh original
- Reduzir malhas > alvo para no máximo alvo_faces
