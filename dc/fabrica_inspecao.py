import contextlib,io,json

def inspecionar(caminho,*,executar=None):
    if executar is None:from dc.inspecionar import main as executar
    b=io.StringIO()
    with contextlib.redirect_stdout(b):codigo=executar([str(caminho),'--json'])
    r=json.loads(b.getvalue())
    if type(codigo) is not int or codigo not in (0,2,3) or not isinstance(r,dict):raise ValueError('resposta inválida')
    return dict(codigo=codigo,resultado=r)
