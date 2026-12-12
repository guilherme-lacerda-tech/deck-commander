import re

def variaveis(perfil):
    s=perfil.get('serial');e=perfil.get('escala');t=perfil.get('texturas')
    if str(perfil.get('plataforma')).lower()!='ps2' or perfil.get('gs')!='pcsx2' or type(e) is not int or not 1<=e<=8 or not isinstance(t,str) or not t.strip() or not isinstance(s,str) or not re.fullmatch(r'[A-Z]{4}(?:_[0-9]{3}\.[0-9]{2}|-[0-9]{5})',s):raise ValueError('perfil GS inválido')
    return dict(PS2_GS='pcsx2',PS2_SCALE=str(e),PS2_PCSX2GS_SERIAL=s.replace('_','-').replace('.',''),PS2_PCSX2GS_TEX=t)
