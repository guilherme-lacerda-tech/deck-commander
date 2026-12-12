Função `resumir_entradas(entradas)` deve:
- Agrupar entradas por tipo (texturas, áudio, vídeo, malhas, desconhecido, cifrado)
- Somar entradas e bytes declarados em cada grupo
- Contar entradas cifradas apenas em 'cifrado', independentemente da extensão
- Retornar dicionário com total_entradas, total_bytes e grupos
- Levantar ValueError se tamanho for negativo ou não-int
- Manter certificado=False e método com aviso de VRAM/FPS
