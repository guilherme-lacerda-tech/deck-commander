from dc.ps3_pkg_cab_v3 import cabecalho
from dc.ps3_pkg_meta_v3 import tipo_conteudo

def listar(caminho):
    cab=cabecalho(caminho); ct=tipo_conteudo(caminho,cab)
    keys=('content_id','pkg_type','revision','item_count','total_size','data_offset','data_size')
    return dict({k:cab[k] for k in keys},content_type=ct,categoria={5:'jogo',4:'dados_ou_patch'}.get(ct,'desconhecida'),cifrada=True,itens=None)
