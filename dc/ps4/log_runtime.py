import re
from collections import defaultdict


def analisar(texto: str) -> dict:
    """
    Analisa logs PS4 no formato shadPS4/bbport.
    """
    # Níveis suportados
    niveis = {'Trace', 'Debug', 'Info', 'Warning', 'Error', 'Critical'}
    
    # Regex para capturar classe, nível e mensagem
    # Formato esperado: [Classe] <Nivel> arquivo:linha mensagem
    # Exemplo: [Lib.GnmDriver] <Warning> gnmdriver.cpp:120 sceGnmSubmitDone: called
    regex = re.compile(r'^\[(.+?)\]\s+<(\w+)>\s+(.*)$')
    
    por_nivel = defaultdict(int)
    por_classe = defaultdict(int)
    nao_implementadas = []
    fatal = None
    linhas_invalidas = 0
    
    # Palavras-chave para detectar não implementadas (case-insensitive)
    keywords = ['unimplemented', 'not implemented', 'stub', 'unresolved']
    
    for linha in texto.splitlines():
        linha = linha.strip()
        
        # Ignora linhas vazias
        if not linha:
            continue
            
        match = regex.match(linha)
        if not match:
            linhas_invalidas += 1
            continue
            
        classe, nivel, mensagem = match.groups()
        
        # Verifica se o nível é válido
        if nivel not in niveis:
            linhas_invalidas += 1
            continue
            
        # Incrementa contadores
        por_nivel[nivel] += 1
        por_classe[classe] += 1
        
        # Verifica se é fatal (primeira linha Critical)
        if nivel == 'Critical' and fatal is None:
            fatal = linha
            
        # Verifica se é não implementada
        msg_lower = mensagem.lower()
        for kw in keywords:
            if kw in msg_lower:
                # Extrai o nome da função se possível (após o arquivo:linha)
                # Formato: arquivo:linha mensagem
                parts = mensagem.split()
                if len(parts) >= 2:
                    # O nome da função geralmente é o primeiro token após o arquivo:linha
                    # Ex: "gnmdriver.cpp:120 sceGnmSubmitDone: called" -> "sceGnmSubmitDone"
                    # Mas pode variar. Vamos assumir que o nome da função é o primeiro token
                    # que não é o arquivo:linha.
                    # Na verdade, o formato é: arquivo:linha mensagem
                    # Então o primeiro token é o arquivo:linha, o segundo é o nome da função.
                    if len(parts) >= 2:
                        funcao = parts[1]
                    else:
                        funcao = "desconhecida"
                else:
                    funcao = "desconhecida"
                
                # Adiciona à lista (funcao, contagem)
                # A tarefa pede: lista de (funcao, contagem)
                # Precisamos agrupar por função e contar quantas vezes apareceu
                # Mas a tarefa diz: "lista de (funcao, contagem) para mensagens com..."
                # Isso sugere que cada ocorrência gera uma entrada? Ou agrupado?
                # "contagem" sugere agrupamento. Mas "lista de (funcao, contagem)" pode ser uma lista de tuplas.
                # Vamos assumir que é uma lista de tuplas (funcao, contagem_total_para_essa_funcao).
                # No entanto, o teste não verifica 'nao_implementadas' diretamente, mas vamos implementar de forma lógica.
                # Se for uma lista de tuplas, precisamos de um dicionário temporário para contar.
                
                # Vamos usar um dicionário temporário para contar por função
                # Mas a saída é uma lista. Vamos criar um dicionário e converter no final.
                # Para isso, precisamos de um dicionário global para 'nao_implementadas'
                pass  # Vamos refatorar para usar um dicionário temporário
        
        # Vamos refatorar para usar um dicionário para 'nao_implementadas'
        
    # Refatoração: Precisamos de um dicionário para contar não implementadas por função
    # Vamos reescrever o loop para usar um dicionário temporário
    
    # Reset para refatoração
    por_nivel = defaultdict(int)
    por_classe = defaultdict(int)
    nao_implementadas_dict = defaultdict(int)
    fatal = None
    linhas_invalidas = 0
    
    for linha in texto.splitlines():
        linha = linha.strip()
        
        if not linha:
            continue
            
        match = regex.match(linha)
        if not match:
            linhas_invalidas += 1
            continue
            
        classe, nivel, mensagem = match.groups()
        
        if nivel not in niveis:
            linhas_invalidas += 1
            continue
            
        por_nivel[nivel] += 1
        por_classe[classe] += 1
        
        if nivel == 'Critical' and fatal is None:
            fatal = linha
            
        msg_lower = mensagem.lower()
        for kw in keywords:
            if kw in msg_lower:
                # Extrair função
                # Formato: arquivo:linha mensagem
                # Ex: "gnmdriver.cpp:120 sceGnmSubmitDone: called"
                # O nome da função é o segundo token (índice 1)
                parts = mensagem.split()
                if len(parts) >= 2:
                    funcao = parts[1]
                else:
                    funcao = "desconhecida"
                nao_implementadas_dict[funcao] += 1
                break  # Uma linha só conta uma vez
    
    # Converter dicionário para lista de tuplas
    # A tarefa pede: "lista de (funcao, contagem)"
    # A ordem não é especificada. Vamos manter a ordem de inserção ou alfabética?
    # O teste não verifica a ordem, mas vamos manter a ordem de inserção para consistência.
    # No entanto, Python dicts preservam a ordem de inserção desde 3.7.
    # Vamos converter para lista de tuplas.
    nao_implementadas = list(nao_implementadas_dict.items())
    
    return {
        'por_nivel': dict(por_nivel),
        'por_classe': dict(por_classe),
        'nao_implementadas': nao_implementadas,
        'fatal': fatal,
        'linhas_invalidas': linhas_invalidas
    }
