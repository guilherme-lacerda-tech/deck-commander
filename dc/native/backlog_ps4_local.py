"""Gera uma correção de consumo não limitado na verificação de segmentos."""
from pathlib import Path
from dc.native.backlog_ppu_local import _put

def expandir(repo: Path, slots: dict[str,Path]):
    test_name='test_dinamico_ps4_limite_segmentos.py'
    spec_name='dinamico_ps4_limite_segmentos.md'
    test='''import pytest
from dc.ps4_vm_guard_local import validar_segmentos

def test_limite_de_entrada_e_segmentos_adjacentes():
    with pytest.raises(ValueError): validar_segmentos([(i*2, 1, 'r') for i in range(4097)])
    assert validar_segmentos([(i*2, 1, 'r') for i in range(256)]) is True

def test_protecoes_anteriores():
    with pytest.raises(ValueError): validar_segmentos([(0,4096,'rx'),(2048,4096,'rw')])
    with pytest.raises(ValueError): validar_segmentos([(True,4096,'r')])
    with pytest.raises(ValueError): validar_segmentos([(0,4096,'wx')])
'''
    spec=('Evolua dc/ps4_vm_guard_local.py. A comparação de segmentos aceita entrada sem limite e tem custo quadrático. '
          'Recuse com ValueError listas com mais de 4096 segmentos antes de percorrê-las; mantenha toda a validação '
          'existente, W^X, sobreposição, tipos e overflow. Prefira algoritmo O(n log n) por ordenação. '
          'Sem acessar SO, rede, código protegido ou arquivos. Não representa execução de jogo.\n')
    _put(repo/'specs'/spec_name,spec); _put(repo/'tests'/test_name,test)
    for slot in slots.values():
        if Path(slot).resolve()!=repo.resolve(): _put(Path(slot)/'tests'/test_name,test)
    return [{'id':'DYN-PS4-MEM-LIMIT','slot':'ps4','platform':'ps4','spec':spec_name,
      'test':'tests/'+test_name,'output':'dc/ps4_vm_guard_local.py','depends':'AUTO-PS4-MEM-TYPES-FIX'}]
