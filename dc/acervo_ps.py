import os
from typing import Optional


def formato(caminhos: list[str]) -> dict | None:
    # Normalizar caminhos para comparação (usando '/' como separador)
    # A spec diz "comparação insensível a maiúsculas" e usar '/'
    
    # (a) PS4 pasta: X/eboot.bin e X/sce_sys/param.sfo
    # Procurar por eboot.bin e sce_sys/param.sfo (case-insensitive)
    eboot_paths = []
    param_paths = []
    
    for p in caminhos:
        p_lower = p.lower()
        parts = p.split('/')
        # eboot.bin: último componente é 'eboot.bin'
        if parts and parts[-1].lower() == 'eboot.bin':
            eboot_paths.append(p)
        # sce_sys/param.sfo: penúltimo é 'sce_sys' e último é 'param.sfo'
        if len(parts) >= 2 and parts[-2].lower() == 'sce_sys' and parts[-1].lower() == 'param.sfo':
            param_paths.append(p)
    
    if eboot_paths and param_paths:
        # Determinar X (raiz)
        # Para eboot.bin: se é 'eboot.bin' (sem diretório), X = ''
        # Se é 'X/eboot.bin', X = 'X'
        # Para param.sfo: se é 'sce_sys/param.sfo', X = ''
        # Se é 'X/sce_sys/param.sfo', X = 'X'
        
        # Extrair X de eboot_paths
        x_eboot = set()
        for p in eboot_paths:
            parts = p.split('/')
            if len(parts) == 1:
                x_eboot.add('')
            else:
                x_eboot.add('/'.join(parts[:-1]))
        
        # Extrair X de param_paths
        x_param = set()
        for p in param_paths:
            parts = p.split('/')
            if len(parts) == 2:  # sce_sys/param.sfo
                x_param.add('')
            elif len(parts) >= 3:
                x_param.add('/'.join(parts[:-2]))
        
        # Interseção
        x_comum = x_eboot & x_param
        if x_comum:
            # Usar o primeiro (ou qualquer, pois deve ser o mesmo)
            # Para consistência, usar o primeiro em ordem alfabética
            x = sorted(x_comum)[0]
            return {'console': 'ps4', 'formato': 'ps4_pasta', 'raiz': x}
    
    # (b) PS3 pasta: X/PS3_GAME/USRDIR/EBOOT.BIN
    # Procurar por EBOOT.BIN com PS3_GAME/USRDIR no caminho
    ps3_pasta_paths = []
    for p in caminhos:
        p_lower = p.lower()
        parts = p.split('/')
        # Deve ter PS3_GAME/USRDIR/EBOOT.BIN
        if len(parts) >= 3 and parts[-1].lower() == 'eboot.bin' and parts[-2].lower() == 'usrdir' and parts[-3].lower() == 'ps3_game':
            ps3_pasta_paths.append(p)
    
    if ps3_pasta_paths:
        # Extrair X
        x_set = set()
        for p in ps3_pasta_paths:
            parts = p.split('/')
            if len(parts) >= 3:
                x_set.add('/'.join(parts[:-3]))
        if x_set:
            x = sorted(x_set)[0]
            return {'console': 'ps3', 'formato': 'ps3_pasta', 'raiz': x}
    
    # (c) .pkg
    pkg_paths = [p for p in caminhos if p.lower().endswith('.pkg')]
    if pkg_paths:
        # Ordenar alfabeticamente
        pkg_paths_sorted = sorted(pkg_paths)
        first_pkg = pkg_paths_sorted[0]
        nome_sem_ext = first_pkg[:-4]  # remover '.pkg'
        
        # Verificar sufixos
        # PS4: 'cusa'
        # PS3: 'npub', 'npeb', 'bles', 'bces', 'blus', 'bcus'
        
        # A spec diz: 'cusa' => ps4_pkg; 'npub'/'npeb'/'bles'/'bces'/'blus'/'bcus' => ps3_pkg
        # Mas os nomes reais podem ter prefixos. Vamos verificar se o nome termina com esses sufixos.
        
        # Verificar PS4 primeiro
        if nome_sem_ext.lower().endswith('cusa'):
            return {'console': 'ps4', 'formato': 'ps4_pkg', 'raiz': first_pkg}
        
        # Verificar PS3
        ps3_suffixes = ['npub', 'npeb', 'bles', 'bces', 'blus', 'bcus']
        for suf in ps3_suffixes:
            if nome_sem_ext.lower().endswith(suf):
                return {'console': 'ps3', 'formato': 'ps3_pkg', 'raiz': first_pkg}
        
        return None
    
    # (d) .iso
    iso_paths = [p for p in caminhos if p.lower().endswith('.iso')]
    if iso_paths:
        # Ordenar alfabeticamente
        iso_paths_sorted = sorted(iso_paths)
        termos = ['ps3', 'bles', 'blus', 'bces', 'bcus']
        
        for p in iso_paths_sorted:
            p_lower = p.lower()
            for termo in termos:
                if termo in p_lower:
                    return {'console': 'ps3', 'formato': 'ps3_iso', 'raiz': p}
        
        return None
    
    return None


def estado_porta(formato: str | None, integro: bool) -> str:
    """
    Determina o estado da porta com base no formato e integridade.
    """
    if not integro:
        return 'integridade_falhou'
    
    if formato is None:
        return 'aguardando_analise'
    
    if formato == 'ps4_pasta' or formato == 'ps3_pasta':
        return 'aguardando_analise_porta'
    
    if formato == 'ps3_iso':
        return 'aguardando_extracao'
    
    if formato.endswith('_pkg'):
        return 'aguardando_componentes'
    
    return 'desconhecido'


def conferir(esperado: dict[str, str], atual: dict[str, str]) -> dict:
    """
    Compara dois dicionários caminho->sha256.
    Retorna um dicionário com:
    - 'ok': bool (True se todas as entradas de 'esperado' estão em 'atual' com o mesmo valor)
    - 'faltando': lista de caminhos em 'esperado' que não estão em 'atual'
    - 'divergentes': lista de caminhos que estão em ambos mas com valores diferentes
    - 'extras': lista de caminhos em 'atual' que não estão em 'esperado'
    """
    faltando = []
    divergentes = []
    extras = []
    
    # Verificar entradas de 'esperado'
    for caminho, sha in esperado.items():
        if caminho not in atual:
            faltando.append(caminho)
        elif atual[caminho] != sha:
            divergentes.append(caminho)
    
    # Verificar extras em 'atual'
    for caminho in atual:
        if caminho not in esperado:
            extras.append(caminho)
    
    ok = len(faltando) == 0 and len(divergentes) == 0 and len(extras) == 0
    
    return {
        'ok': ok,
        'faltando': sorted(faltando),
        'divergentes': sorted(divergentes),
        'extras': sorted(extras)
    }
