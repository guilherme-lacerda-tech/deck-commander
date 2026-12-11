import re

def plano(jogo: dict, runtime: dict, raiz_perfil: str) -> dict:
    title_id = jogo['title_id']
    versao = jogo['versao']
    pasta = jogo['pasta']
    
    if not re.match(r'^[A-Z]{4}[0-9]{5}$', title_id):
        raise ValueError(f"Title ID inválido: {title_id}")
    
    if '..' in pasta:
        raise ValueError(f"Pasta contém '..': {pasta}")
    
    if versao not in runtime['versoes_aceitas']:
        raise ValueError(f"Versão {versao} não é aceita. Versões aceitas: {runtime['versoes_aceitas']}")
    
    perfil = f"{raiz_perfil}/{title_id}/{versao}"
    
    return {
        'argv': [runtime['executavel'], f"{pasta}/eboot.bin"],
        'env': {
            'MANGOHUD': '1',
            'MANGOHUD_CONFIG': f"output_folder={perfil}/bench autostart_log=1",
            'HOME': f"{perfil}/home"
        },
        'perfil': perfil,
        'log': f"{perfil}/runtime.log",
        'mangohud_csv_dir': f"{perfil}/bench"
    }
