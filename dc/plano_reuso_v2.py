import re
from copy import deepcopy
def planejar(origem,alvo,funcoes_origem,funcoes_alvo,*,comparar=None):
    if not isinstance(origem,dict) or not isinstance(alvo,dict) or origem.get('jogo')!='gow1' or alvo.get('jogo') not in ('gow2','dmc3','sotc'):raise ValueError('perfil inválido')
    r=dict(jogo=alvo['jogo'],estado='identidade_pendente',exatas=[],candidatas=[],novas=[],faltam=['identidade_exata','testes_semanticos','ligacoes_build','teste_deck'])
    def valid(p):return isinstance(p.get('serial'),str) and bool(p['serial'].strip()) and isinstance(p.get('elf_sha256'),str) and re.fullmatch('[0-9a-fA-F]{64}',p['elf_sha256'])
    if not all(valid(p) for p in (origem,alvo)):return r
    if comparar is None:
        from dc.funcao_comparar import comparar
    r['estado']='analise_nao_validada';r['faltam'].remove('identidade_exata')
    for m in comparar(funcoes_origem,funcoes_alvo):
        if not isinstance(m,dict) or type(m.get('destino'))is not int or not isinstance(m.get('origens'),list) or m.get('classe') not in ('novo','exato','candidato'):raise ValueError('match inválido')
        k='novas' if m['classe']=='novo' else 'exatas' if m['classe']=='exato' and len(m['origens'])==1 else 'candidatas';r[k].append(deepcopy(m))
    return r
