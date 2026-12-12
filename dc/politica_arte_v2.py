ANTIGAS=set('ps1 ps2 psp nes snes n64 gamecube wii ds 3ds megadrive dreamcast saturn xbox'.split())
def decidir(plataforma,acao):
    if not isinstance(plataforma,str) or not isinstance(acao,str):raise ValueError('entrada inválida')
    p=plataforma.lower();a=acao.lower()
    if p not in ANTIGAS|{'ps3','ps4','xbox360','xboxone','pc'} or a not in {'modernizar','otimizar','preservar'}:raise ValueError('política desconhecida')
    return a!='modernizar' or p in ANTIGAS
