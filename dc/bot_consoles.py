def responder(console: str, args: list[str], estado: dict) -> dict:
    if console not in ('ps4', 'ps3'):
        raise ValueError("Console deve ser 'ps4' ou 'ps3'")
    
    subcomando = args[0].lower() if args else 'status'
    
    if console == 'ps4':
        if subcomando == 'status':
            build = estado.get('ps4_build', None)
            if build is None:
                texto = "PS4 não iniciado"
            elif build == 'pronto':
                texto = "PS4 port compilado"
            elif build == 'compilando':
                texto = "PS4 compilando"
            elif build == 'falhou':
                erro = estado.get('ps4_erro', '')
                texto = f"PS4 falhou: {erro}"
            else:
                texto = f"PS4 {build}"
            
            nivel = estado.get('ps4_nivel')
            if nivel:
                texto += f" (nível: {nivel})"
                
            return {'texto': texto, 'acao': None}
        
        elif subcomando == 'qualidade':
            nivel = args[1].lower() if len(args) > 1 else None
            niveis_validos = ('medio', 'baixo', 'minimo')
            if nivel in niveis_validos:
                return {
                    'texto': f"Qualidade definida como {nivel}",
                    'acao': {'tipo': 'qualidade', 'console': 'ps4', 'nivel': nivel}
                }
            else:
                return {
                    'texto': "Uso: qualidade <medio|baixo|minimo>",
                    'acao': None
                }
        
        elif subcomando == 'jogos':
            jogos = estado.get('jogos_ps4', [])
            if not jogos:
                texto = "PS4 nenhum"
            else:
                linhas = [f"{j['titulo']} ({j['id']})" for j in jogos]
                texto = "PS4\n" + "\n".join(linhas)
            return {'texto': texto, 'acao': None}
    
    elif console == 'ps3':
        if subcomando == 'status':
            cobertura = estado.get('ps3_cobertura')
            if isinstance(cobertura, (int, float)):
                texto = f"PS3 {round(cobertura * 100)}%"
            else:
                texto = "PS3 sem medição"
            return {'texto': texto, 'acao': None}
    
    # Subcomando desconhecido
    return {
        'texto': "Uso",
        'acao': None
    }
