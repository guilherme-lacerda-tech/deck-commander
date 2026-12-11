import os
from typing import Dict, Any

def classificar(cabecalhos: Dict[str, bytes], tamanhos: Dict[str, int]) -> Dict[str, Any]:
    eboot_data = cabecalhos.get('eboot.bin')
    param_sfo_data = cabecalhos.get('sce_sys/param.sfo')
    
    # Determinar estado do eboot
    if eboot_data is None:
        eboot_type = 'ausente'
    elif eboot_data.startswith(b'\x7fELF'):
        eboot_type = 'elf'
    elif eboot_data.startswith(b'\x4f\x15\x3d\x1d'):
        eboot_type = 'self'
    else:
        eboot_type = 'desconhecido'
    
    # Verificar presença de arquivos obrigatórios
    has_eboot = 'eboot.bin' in cabecalhos and cabecalhos['eboot.bin'] is not None and tamanhos.get('eboot.bin', 0) > 0
    has_param_sfo = 'sce_sys/param.sfo' in cabecalhos and cabecalhos['sce_sys/param.sfo'] is not None and tamanhos.get('sce_sys/param.sfo', 0) > 0
    
    # Determinar estado geral
    if has_eboot and has_param_sfo:
        if eboot_type == 'elf':
            estado = 'decifrado'
        elif eboot_type == 'self':
            estado = 'cifrado'
        else:
            estado = 'incompleto'
    else:
        estado = 'incompleto'
    
    # Determinar arquivos faltando
    faltando = []
    if not has_eboot:
        faltando.append('eboot.bin')
    if not has_param_sfo:
        faltando.append('sce_sys/param.sfo')
    
    # Ordenar a lista de faltantes
    faltando.sort()
    
    return {
        'estado': estado,
        'faltando': faltando,
        'eboot': eboot_type
    }
