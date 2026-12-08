def rota(formatos):
    """
    Seleciona o módulo e função corretos para inspeção de rota de arquivos.
    Prioridade: PS3 candidate > iso genérica; PS2 explícito > iso genérica.
    NPDRM: somente pkg_type==1.
    """
    if not formatos:
        return None

    formato_list = []
    for f in formatos:
        if isinstance(f, dict):
            formato_list.append(f)
        else:
            formato_list.append({'id': f, 'campos': {}})

    # Tabela de mapeamento: id -> (modulo, funcao)
    tabela = {
        'ps3_disc_candidate': ('dc.ps3_disco', 'info'),
        'ps3_disco': ('dc.ps3_disco', 'info'),
        'ps4_pkg': ('dc.ps4_pkg', 'listar'),
        'npdrm_pkg': ('dc.ps3_pkg', 'listar'),
        'ps2_iso': ('dc.iso9660_leitor', 'ler_system_cnf'),
        'iso9660': ('dc.iso9660_leitor', 'ler_system_cnf'),
        'pfs0': ('dc.pfs_hfs_leitor', 'listar'),
        'hfs0': ('dc.pfs_hfs_leitor', 'listar'),
        'pbp': ('dc.pbp_leitor', 'listar'),
        'gamecube_disc': ('dc.gc_wii_disco', 'listar'),
        'wii_disc': ('dc.gc_wii_disco', 'listar'),
        'nds': ('dc.nds_fs', 'listar'),
        'xdvdfs_partition': ('dc.xiso_leitor', 'listar'),
        'stfs_con': ('dc.stfs_tabela', 'listar'),
        'live': ('dc.stfs_tabela', 'listar'),
        'pi_rs': ('dc.stfs_tabela', 'listar'),
        'param_sfo': ('dc.sfo_resumo', 'resumir'),
        'unityfs': ('dc.unityfs_blocos', 'resumir'),
        'gltf': ('dc.gltf_resumo', 'resumir'),
        'elf32': ('dc.elf_segmentos', 'resumir'),
        'elf64': ('dc.elf_segmentos', 'resumir'),
        'elf_be': ('dc.elf_segmentos', 'resumir'),
        'elf_le': ('dc.elf_segmentos', 'resumir'),
        'ktx2': ('dc.ktx2_niveis', 'resumir'),
        'wav': ('dc.audio_info', 'info'),
        'vag': ('dc.audio_info', 'info'),
        'psarc': ('dc.psarc_leitor', 'listar'),
        'cpk': ('dc.cpk_toc', 'listar'),
        'pak': ('dc.pak_indice', 'listar')
    }

    # Lógica de prioridade
    # 1. Verificar NPDRM (pkg_type==1)
    npdrm_found = False
    ps3_candidate_found = False
    ps2_found = False

    for item in formato_list:
        if item['id'] == 'npdrm_pkg':
            if item['campos'].get('pkg_type') == 1:
                return tabela.get('npdrm_pkg')
            else:
                return None
        if item['id'] == 'ps3_disc_candidate':
            npdrm_found = True
            ps3_candidate_found = True
        if item['id'] == 'ps2_iso':
            ps2_found = True

    # Se houver NPDRM válido, priorizar PS3 candidate sobre iso genérica
    if npdrm_found:
        if ps3_candidate_found:
            return tabela.get('ps3_disc_candidate')
        else:
            # Sem candidate, retorna o primeiro encontrado (iso genérica)
            for item in formato_list:
                if item['id'] in tabela:
                    return tabela[item['id']]
    else:
        # Sem NPDRM: Priorizar PS2 explícito sobre iso genérica
        if ps2_found:
            # Se tem PS2, prioriza PS2, depois outros
            for item in formato_list:
                if item['id'] == 'ps2_iso':
                    return tabela.get('ps2_iso')
                elif item['id'] in tabela:
                    return tabela[item['id']]
        else:
            # Sem PS2, retorna o primeiro encontrado (iso genérica)
            for item in formato_list:
                if item['id'] in tabela:
                    return tabela[item['id']]

    return None
