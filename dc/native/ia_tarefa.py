from __future__ import annotations
import re
import json
import urllib.request
from typing import Optional


def extrair_codigo(texto: str) -> str:
    """
    Remove blocos  e retorna o conteúdo do PRIMEIRO bloco
    ```python``` ou ``` (sem linguagem). Se não houver bloco, retorna o texto inteiro.
    Sempre retorna .strip() + "\n".
    """
    # Remove blocos 
    texto_limpo = re.sub(r'<think>.*?</think>', '', texto, flags=re.S)
    
    # Tenta encontrar o primeiro bloco de código
    # Padrão para ```python...``` ou ```...```
    padrao = r'```(?:python)?\n(.*?)```'
    match = re.search(padrao, texto_limpo, flags=re.S)
    
    if match:
        codigo = match.group(1)
        return codigo.strip() + "\n"
    
    # Se não houver bloco, retorna o texto inteiro limpo
    return texto_limpo.strip() + "\n"


def montar_prompt(spec: str, contexto: dict[str, str], oraculo: str, erro_anterior: Optional[str], limite: int = 24000) -> str:
    """
    Monta o prompt com as seções:
    - TAREFA:
    - TESTE-ORÁCULO:
    - CONTEXTO <caminho>: (para cada arquivo no contexto)
    - ERRO DA TENTATIVA ANTERIOR: (apenas se erro_anterior não for None)
    
    Trunca o conteúdo dos arquivos de contexto e, se necessário, o erro,
    mantendo o FIM, para que len(resultado) <= limite.
    spec e oráculo nunca são truncados.
    Cada caminho de contexto sempre aparece.
    """
    partes = []
    
    # Seção TAREFA
    partes.append(f"TAREFA:\n{spec}\n")
    
    # Seção TESTE-ORÁCULO
    partes.append(f"TESTE-ORÁCULO:\n{oraculo}\n")
    
    # Seção CONTEXTO
    for caminho, conteudo in contexto.items():
        partes.append(f"CONTEXTO {caminho}:\n")
        # Trunca se necessário, mantendo o fim
        if len(conteudo) > (limite - len("".join(partes)) - 1000):
            # Mantém os últimos 1000 caracteres
            conteudo = conteudo[-1000:]
        partes.append(conteudo + "\n")
    
    # Seção ERRO DA TENTATIVA ANTERIOR
    if erro_anterior is not None:
        partes.append("ERRO DA TENTATIVA ANTERIOR:\n")
        if len("".join(partes)) + len(erro_anterior) > limite:
            # Trunca o erro mantendo o fim
            erro_anterior = erro_anterior[-(limite - len("".join(partes)))]
        partes.append(erro_anterior + "\n")
    
    resultado = "".join(partes)
    
    # Ajuste final se ultrapassar limite (truncando o contexto se necessário)
    while len(resultado) > limite:
        # Encontra o último bloco de contexto e reduz seu conteúdo
        for caminho in reversed(list(contexto.keys())):
            if caminho in resultado:
                # Reduz o conteúdo deste arquivo
                inicio_bloco = resultado.find(f"CONTEXTO {caminho}:")
                fim_bloco = resultado.find("\n\n", inicio_bloco)
                if fim_bloco == -1:
                    fim_bloco = len(resultado)
                conteudo_atual = resultado[inicio_bloco:fim_bloco]
                novo_conteudo = conteudo_atual[:-100] # Reduz em 100 chars
                resultado = resultado[:inicio_bloco] + novo_conteudo + resultado[fim_bloco:]
                break
        else:
            # Se não conseguir reduzir contexto, reduz o erro anterior
            if "ERRO DA TENTATIVA ANTERIOR:" in resultado:
                inicio_erro = resultado.find("ERRO DA TENTATIVA ANTERIOR:")
                fim_erro = resultado.rfind("\n")
                if fim_erro > inicio_erro:
                    erro_atual = resultado[inicio_erro:fim_erro]
                    novo_erro = erro_atual[:-100]
                    resultado = resultado[:inicio_erro] + novo_erro + resultado[fim_erro:]
                else:
                    break
            else:
                break
    
    return resultado


def chamar(modelo: str, prompt: str, *, url: str = "http://127.0.0.1:8091/v1/chat/completions", projeto: str = "dc", papel: str = "codigo", timeout: float = 1800, urlopen=urllib.request.urlopen) -> dict:
    """
    Chama o modelo local via POST JSON.
    
    Retorna:
    {
        "texto": str,
        "backend": str (ou "desconhecido"),
        "segundos": float,
        "tokens_saida": int
    }
    """
    import time
    
    start_time = time.time()
    
    payload = {
        "model": modelo,
        "temperature": 0.2,
        "max_tokens": 4096,
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ]
    }
    
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode('utf-8'),
        headers={
            "Content-Type": "application/json",
            "X-Projeto": projeto,
            "X-Papel": papel
        },
        method="POST"
    )
    
    with urlopen(req, timeout=timeout) as r:
        resposta = json.load(r)
    
    elapsed = time.time() - start_time
    
    choices = resposta.get("choices", [])
    if choices:
        content = choices[0].get("message", {}).get("content", "")
    else:
        content = ""
    
    usage = resposta.get("usage", {})
    tokens_saida = usage.get("completion_tokens", 0)
    
    backend_info = resposta.get("x_no", {})
    backend = backend_info.get("backend", "desconhecido")
    
    return {
        "texto": content,
        "backend": backend,
        "segundos": elapsed,
        "tokens_saida": tokens_saida
    }
