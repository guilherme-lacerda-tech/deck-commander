`inventario_gltf(caminho: str) -> dict` em `dc/acervo_carga_estatica.py`, delegando a `gltf_resumo.resumir` quando aplicável, sem GPU/rede e sem abrir `uri`/BIN externos.
Retorno mínimo: `{'formato','malhas','materiais','texturas','buffers','total_bytes_buffers'}`, com inteiros e lista de inteiros.
`.gltf`: ler JSON UTF-8, `formato='gltf'`, contagens `len(meshes/materials/textures or [])`; seções ausentes valem 0.
`buffers=[b['byteLength'] for b in (buffers or [])]` na ordem declarada; `total_bytes_buffers=sum(buffers)`, apenas dos metadados.
`.glb`: validar magic `glTF`, versão, comprimentos e chunk JSON; `formato='glb'`, mesmas contagens a partir do JSON do chunk.
JSON malformado, GLB inválido, arquivo ilegível ou `byteLength` inválido/ausente: levantar/propagar `ValueError`, sem retorno parcial.
Preservar `resumir(entradas)` atual inalterado.
