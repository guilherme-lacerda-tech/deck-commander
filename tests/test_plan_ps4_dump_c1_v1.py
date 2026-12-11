import pytest
from dc.ps4.dump_valida import classificar

def test_decifrado_com_elf_e_param_sfo():
    cabecalhos = {
        'eboot.bin': b'\x7fELF',
        'sce_sys/param.sfo': b'PARAM.SFO'
    }
    tamanhos = {
        'eboot.bin': 100,
        'sce_sys/param.sfo': 50
    }
    resultado = classificar(cabecalhos, tamanhos)
    assert resultado['estado'] == 'decifrado'
    assert resultado['eboot'] == 'elf'
    assert resultado['faltando'] == []

def test_decifrado_com_self_e_param_sfo():
    cabecalhos = {
        'eboot.bin': b'\x4f\x15\x3d\x1d',
        'sce_sys/param.sfo': b'PARAM.SFO'
    }
    tamanhos = {
        'eboot.bin': 100,
        'sce_sys/param.sfo': 50
    }
    resultado = classificar(cabecalhos, tamanhos)
    assert resultado['estado'] == 'decifrado'
    assert resultado['eboot'] == 'self'
    assert resultado['faltando'] == []

def test_cifrado_sem_eboot_valido():
    cabecalhos = {
        'eboot.bin': b'invalid',
        'sce_sys/param.sfo': b'PARAM.SFO'
    }
    tamanhos = {
        'eboot.bin': 10,
        'sce_sys/param.sfo': 50
    }
    resultado = classificar(cabecalhos, tamanhos)
    assert resultado['estado'] == 'cifrado'
    assert resultado['eboot'] == 'desconhecido'
    assert resultado['faltando'] == []

def test_incompleto_sem_param_sfo():
    cabecalhos = {
        'eboot.bin': b'\x7fELF'
    }
    tamanhos = {
        'eboot.bin': 100
    }
    resultado = classificar(cabecalhos, tamanhos)
    assert resultado['estado'] == 'incompleto'
    assert resultado['eboot'] == 'desconhecido'
    assert resultado['faltando'] == ['sce_sys/param.sfo']

def test_incompleto_sem_eboot():
    cabecalhos = {
        'sce_sys/param.sfo': b'PARAM.SFO'
    }
    tamanhos = {
        'sce_sys/param.sfo': 50
    }
    resultado = classificar(cabecalhos, tamanhos)
    assert resultado['estado'] == 'incompleto'
    assert resultado['eboot'] == 'ausente'
    assert resultado['faltando'] == ['eboot.bin']

def test_cifrado_com_eboot_curto():
    cabecalhos = {
        'eboot.bin': b'\x7f',
        'sce_sys/param.sfo': b'PARAM.SFO'
    }
    tamanhos = {
        'eboot.bin': 1,
        'sce_sys/param.sfo': 50
    }
    resultado = classificar(cabecalhos, tamanhos)
    assert resultado['estado'] == 'cifrado'
    assert resultado['eboot'] == 'desconhecido'
    assert resultado['faltando'] == []

def test_decifrado_com_elf_e_param_sfo_e_modulo():
    cabecalhos = {
        'eboot.bin': b'\x7fELF',
        'sce_sys/param.sfo': b'PARAM.SFO',
        'sce_module/libc.sprx': b'SPRX'
    }
    tamanhos = {
        'eboot.bin': 100,
        'sce_sys/param.sfo': 50,
        'sce_module/libc.sprx': 200
    }
    resultado = classificar(cabecalhos, tamanhos)
    assert resultado['estado'] == 'decifrado'
    assert resultado['eboot'] == 'elf'
    assert resultado['faltando'] == []

def test_cifrado_com_eboot_self_invalido():
    cabecalhos = {
        'eboot.bin': b'\x4f\x15\x3d',
        'sce_sys/param.sfo': b'PARAM.SFO'
    }
    tamanhos = {
        'eboot.bin': 3,
        'sce_sys/param.sfo': 50
    }
    resultado = classificar(cabecalhos, tamanhos)
    assert resultado['estado'] == 'cifrado'
    assert resultado['eboot'] == 'desconhecido'
    assert resultado['faltando'] == []
