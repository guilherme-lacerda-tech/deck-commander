import os
import struct

from dc.elf_segmentos import resumir
from dc.ps4_vm_guard_local import validar_segmentos


def mapear(path):
    """
    Mapeia um arquivo ELF64 little-endian (machine 62) para uma estrutura de segmentos.
    """
    # 1. Verificar se o arquivo existe e é lível
    if not os.path.isfile(path):
        raise ValueError("Arquivo não encontrado")

    # 2. Ler e resumir o ELF
    elf_info = resumir(path)

    # 3. Validar arquitetura e endianness
    if elf_info['bits'] != 64:
        raise ValueError("Apenas ELF64 é suportado")
    if elf_info['endian'] != 'little':
        raise ValueError("Apenas little-endian é suportado")
    if elf_info['machine'] != 62:
        raise ValueError("Machine 62 (PS4) é obrigatória")

    # 4. Validar que há segmentos
    if not elf_info['segmentos']:
        raise ValueError("Sem segmentos PT_LOAD")

    # 5. Processar segmentos PT_LOAD
    segments = []
    total_memsz = 0

    for seg in elf_info['segmentos']:
        # Extrair campos
        offset = seg['offset']
        vaddr = seg['vaddr']
        filesz = seg['filesz']
        memsz = seg['memsz']
        flags = seg['flags']

        # Validar flags (r=1, w=2, x=4)
        if flags & 1:
            perms = 'r'
        else:
            perms = ''
        if flags & 2:
            perms += 'w'
        if flags & 4:
            perms += 'x'

        # Validar permissões (W^X não permitido)
        if 'w' in perms and 'x' in perms:
            raise ValueError("Permissão W^X não permitida")

        # Validar que memsz >= filesz
        if memsz < filesz:
            raise ValueError("memsz menor que filesz")

        # Validar que o arquivo tem espaço suficiente
        if offset + filesz > os.path.getsize(path):
            raise ValueError("Segmento excede tamanho do arquivo")

        # Ler os dados do segmento
        with open(path, 'rb') as f:
            f.seek(offset)
            data = f.read(filesz)
            if len(data) != filesz:
                raise ValueError("Falha ao ler dados do segmento")

        # Zero-pad para memsz
        if memsz > filesz:
            data += b'\x00' * (memsz - filesz)

        # Adicionar ao lista de segmentos
        segments.append({
            'vaddr': vaddr,
            'data': data,
            'permissions': perms,
            'memsz': memsz
        })

        total_memsz += memsz

    # 6. Validar que a soma de memsz não excede 16 MiB
    if total_memsz > 16 * 1024 * 1024:
        raise ValueError("Soma de memsz excede 16 MiB")

    # 7. Validar entrada
    entry = elf_info['entrada']
    if entry == 0:
        raise ValueError("Endereço de entrada inválido")

    # 8. Validar que a entrada está dentro de um segmento
    entry_found = False
    for seg in segments:
        if seg['vaddr'] <= entry < seg['vaddr'] + seg['memsz']:
            entry_found = True
            break
    if not entry_found:
        raise ValueError("Entrada fora de qualquer segmento")

    # 9. Validar segmentos com guard
    # Converter para formato esperado por validar_segmentos: (addr, size, perms)
    guard_segments = []
    for seg in segments:
        guard_segments.append((seg['vaddr'], seg['memsz'], seg['permissions']))

    validar_segmentos(guard_segments)

    # 10. Retornar estrutura final
    return {
        'entry': entry,
        'segments': [
            {
                'vaddr': seg['vaddr'],
                'data': seg['data'],
                'permissions': seg['permissions']
            }
            for seg in segments
        ],
        'game_executed': False
    }
