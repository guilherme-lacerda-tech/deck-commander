from dc.perfil_jogo import validar
def iniciais():
    return [validar(dict(jogo=j,serial=s,elf_sha1=h,elf_sha256=None,overlays=None,patches=None,escala=None,texturas=None)) for j,s,h in [('gow1','SCUS_973.99','6ab75f15c753ea37fd6053690f82eba93f49ba2c'),('gow2',None,None),('dmc3','SLES_541.86',None),('sotc',None,None)]]
