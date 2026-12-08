import re
def _validar(t):
    if not isinstance(t,dict) or any(type(k)is not int or not 0<=k<2**32 or k%4 or not isinstance(v,str) or not re.fullmatch('[A-Za-z_][A-Za-z0-9_]*',v) for k,v in t.items()):raise ValueError('tabela inválida')
def resolver(pc,tabela):
    _validar(tabela)
    if type(pc)is not int or not 0<=pc<2**32 or pc%4:raise ValueError('pc inválido')
    return tabela[pc]
def emitir(tabela):
    _validar(tabela)
    return '\n'.join(['switch(next_pc) {']+[f'case {k}u: {tabela[k]}(); break;' for k in sorted(tabela)]+['default: return -1;','}'])
