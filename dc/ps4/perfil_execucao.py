def plano(jogo: dict, runtime: dict, raiz_perfil: str) -> dict:
    if jogo['versao'] not in runtime['versoes_aceitas']:
        raise ValueError(f"Versão {jogo['versao']} não é aceita. Versões aceitas: {runtime['versoes_aceitas']}")
    
    title_id = jogo['title_id']
    versao = jogo['versao']
    perfil = f"{raiz_perfil}/{title_id}/{versao}"
    
    return {
        'argv': [runtime['executavel'], f"{jogo['pasta']}/eboot.bin"],
        'env': {
            'MANGOHUD': '1',
            'MANGOHUD_CONFIG': f"output_folder={perfil}/bench autostart_log=1",
            'HOME': f"{perfil}/home"
        },
        'perfil': perfil,
        'log': f"{perfil}/runtime.log",
        'mangohud_csv_dir': f"{perfil}/bench"
    }
