import os
import struct
import copy

from dc.elf_segmentos import resumir
from dc.ps4_vm_guard_local import validar_segmentos


def mapear(path):
    """
    Mapeia um arquivo ELF64 little-endian (machine 62) para uma estrutura de segmentos.
    """
    if not os.path.isfile(path):
        raise ValueError("Arquivo não encontrado")

    elf_info = resumir(path)

    if elf_info['bits'] != 64:
        raise ValueError("Apenas ELF64 é suportado")
    if elf_info['endian'] != 'little':
        raise ValueError("Apenas little-endian é suportado")
    if elf_info['machine'] != 62:
        raise ValueError("Machine 62 (PS4) é obrigatória")

    if not elf_info['segmentos']:
        raise ValueError("Sem segmentos PT_LOAD")

    segments = []
    total_memsz = 0

    for seg in elf_info['segmentos']:
        offset = seg['offset']
        vaddr = seg['vaddr']
        filesz = seg['filesz']
        memsz = seg['memsz']
        flags = seg['flags']

        if flags & 1:
            perms = 'r'
        else:
            perms = ''
        if flags & 2:
            perms += 'w'
        if flags & 4:
            perms += 'x'

        if 'w' in perms and 'x' in perms:
            raise ValueError("Permissão W^X não permitida")

        if memsz < filesz:
            raise ValueError("memsz menor que filesz")

        if offset + filesz > os.path.getsize(path):
            raise ValueError("Segmento excede tamanho do arquivo")

        with open(path, 'rb') as f:
            f.seek(offset)
            data = f.read(filesz)
            if len(data) != filesz:
                raise ValueError("Falha ao ler dados do segmento")

        if memsz > filesz:
            data += b'\x00' * (memsz - filesz)

        segments.append({
            'vaddr': vaddr,
            'data': data,
            'permissions': perms,
            'memsz': memsz
        })

        total_memsz += memsz

    if total_memsz > 16 * 1024 * 1024:
        raise ValueError("Soma de memsz excede 16 MiB")

    entry = elf_info['entrada']
    if entry == 0:
        raise ValueError("Endereço de entrada inválido")

    entry_found = False
    for seg in segments:
        if seg['vaddr'] <= entry < seg['vaddr'] + seg['memsz']:
            entry_found = True
            break
    if not entry_found:
        raise ValueError("Entrada fora de qualquer segmento")

    guard_segments = []
    for seg in segments:
        guard_segments.append((seg['vaddr'], seg['memsz'], seg['permissions']))

    validar_segmentos(guard_segments)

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


def aplicar_relocacoes(image, relocs, base):
    """
    Aplica relocalizações R_X86_64_RELATIVE (tipo 8) a uma imagem ELF.
    """
    if not isinstance(image, dict):
        raise ValueError("image deve ser um dicionário")
    if not isinstance(relocs, list):
        raise ValueError("relocs deve ser uma lista")
    if not isinstance(base, int) or isinstance(base, bool):
        raise ValueError("base deve ser um inteiro não-booleano")
    if base < 0 or base > (2**64 - 1):
        raise ValueError("base excede 64 bits")

    image_copy = copy.deepcopy(image)

    segments = image_copy.get('segments')
    if not isinstance(segments, list):
        raise ValueError("image deve conter 'segments'")

    for seg in segments:
        if not isinstance(seg, dict):
            raise ValueError("Cada segmento deve ser um dicionário")
        vaddr = seg.get('vaddr')
        data = seg.get('data')
        perms = seg.get('permissions')
        if not isinstance(vaddr, int) or isinstance(vaddr, bool):
            raise ValueError("vaddr deve ser um inteiro não-booleano")
        if not isinstance(data, (bytes, bytearray)):
            raise ValueError("data deve ser bytes ou bytearray")
        if not isinstance(perms, str):
            raise ValueError("permissions deve ser string")
        if isinstance(data, bytes):
            seg['data'] = bytearray(data)

    def encontrar_segmento(addr):
        for seg in segments:
            vaddr = seg['vaddr']
            data_len = len(seg['data'])
            if vaddr <= addr < vaddr + data_len:
                return seg
        return None

    for reloc in relocs:
        if not isinstance(reloc, dict):
            raise ValueError("Cada reloc deve ser um dicionário")

        offset = reloc.get('offset')
        rtype = reloc.get('type')
        addend = reloc.get('addend')

        if not isinstance(offset, int) or isinstance(offset, bool):
            raise ValueError("offset deve ser um inteiro não-booleano")
        if not isinstance(rtype, int) or isinstance(rtype, bool):
            raise ValueError("type deve ser um inteiro não-booleano")
        if not isinstance(addend, int) or isinstance(addend, bool):
            raise ValueError("addend deve ser um inteiro não-booleano")

        if rtype != 8:
            raise ValueError("Apenas R_X86_64_RELATIVE (tipo 8) é suportado")

        if offset < 0 or offset > (2**64 - 1):
            raise ValueError("offset excede 64 bits")

        seg = encontrar_segmento(offset)
        if seg is None:
            raise ValueError(f"Offset {offset} não está em nenhum segmento")

        if 'w' not in seg['permissions']:
            raise ValueError("Segmento não é gravável")

        value = base + addend
        if value < 0 or value > (2**64 - 1):
            raise ValueError("Valor calculado excede 64 bits")

        rel_offset = offset - seg['vaddr']
        data = seg['data']
        if rel_offset < 0 or rel_offset + 8 > len(data):
            raise ValueError("Offset fora dos limites do segmento")

        data[rel_offset:rel_offset + 8] = struct.pack('<Q', value)

    image_copy['game_executed'] = False

    return image_copy
