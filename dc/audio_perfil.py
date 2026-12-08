from dc import pcm_resample,pcm_nivel
def preparar(amostras,taxa,canais,taxa_destino,alvo_dbfs=-18):
    if type(taxa)is not int or type(taxa_destino)is not int or taxa_destino<taxa:raise ValueError('downsample não suportado')
    a=pcm_nivel.medir(amostras);b=pcm_resample.converter(amostras,taxa,taxa_destino,canais);b=pcm_nivel.normalizar(b,alvo_dbfs)
    return dict(amostras=b,taxa=taxa_destino,canais=canais,antes=a,depois=pcm_nivel.medir(b))
