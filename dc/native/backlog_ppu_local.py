"""Expande lacunas verificáveis da família PPC lógica imediata.

Os oráculos e especificações vêm de descrições determinísticas revisadas;
respostas de modelos nunca viram testes nem comandos executáveis.
"""
from pathlib import Path

STEPS = [('ORIS',25,'or',16),('XORI',26,'xor',0),('XORIS',27,'xor',16)]

def _put(path: Path, content: str):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if path.read_text(encoding='utf8').replace('\r\n','\n') != content:
            raise ValueError('oráculo ou especificação existente diverge: '+str(path))
        return
    with path.open('x',encoding='utf8',newline='\n') as out: out.write(content)

def expandir(repo: Path, slots: dict[str,Path]):
    result=[]; previous='AUTO-PS3-PPU-ORI-FIX'; accumulated=[]
    for name, opcode, operation, shift in STEPS:
        ident='DYN-PS3-PPU-'+name
        accumulated.append((opcode,operation,shift))
        test_name='test_dinamico_ppu_'+name.lower()+'.py'
        spec_name='dinamico_ppu_'+name.lower()+'.md'
        tests='import pytest\nfrom dc.ps3_ppu_exec_local import executar\n\n'
        tests+='def test_ori_gpr_zero_e_addi_existentes():\n r=[0]*32; r[0]=0x1000\n assert executar((24<<26)|(4<<16)|0x123,r)[4] == 0x1123\n assert executar((14<<26)|(4<<21)|1,r)[4] == 1\n r[3]=2\n assert executar((15<<26)|(4<<21)|(3<<16)|0xffff,r)[4] == (2-65536) % 2**64\n\n'
        for op, kind, sh in accumulated:
            expression='(0x5a1234567890abcd | (0x91a5 << %d))' % sh if kind=='or' else '(0x5a1234567890abcd ^ (0x91a5 << %d))' % sh
            tests+=f'def test_opcode_{op}():\n r=[0]*32; r[0]=0x5a1234567890abcd; original=r[:]\n result=executar(({op}<<26)|(4<<16)|0x91a5,r)\n assert result[4] == {expression}\n assert r == original\n\n'
        tests+='def test_entrada_invalida():\n\n with pytest.raises(ValueError): executar(-1,[0]*32)\n'
        additions=', '.join(f'{n} opcode {o} ({k.upper()} imediato {s} bits à esquerda)' for n,o,k,s in STEPS[:len(accumulated)])
        spec=(f'Evolua dc/ps3_ppu_exec_local.py, preservando ADDI, ADDIS, ORI, validações e imutabilidade. '
          f'Implemente {additions}; RS=(instr>>21)&31 deve ler GPR0 normalmente, RA=(instr>>16)&31 '
          f'é destino, imediato=instr&65535 sem sinal. Resultado em 64 bits. Instruções desconhecidas '
          f'e entradas inválidas geram ValueError. Sem SO, rede ou arquivos. Não constitui gameplay.\n')
        _put(repo/'specs'/spec_name,spec)
        _put(repo/'tests'/test_name,tests)
        for slot in slots.values():
            if Path(slot).resolve()!=repo.resolve(): _put(Path(slot)/'tests'/test_name,tests)
        result.append({'id':ident,'slot':'ollama','platform':'ps3','spec':spec_name,
          'test':'tests/'+test_name,'output':'dc/ps3_ppu_exec_local.py','depends':previous})
        previous=ident
    return result
