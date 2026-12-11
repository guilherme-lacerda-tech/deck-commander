from __future__ import annotations
import re
import json
import urllib.request
from typing import Optional


def extrair_codigo(texto: str) -> str:
    """Retorna o maior bloco de código que compila.

    Candidatos: cada bloco cercado por ``` e o trecho do primeiro fence a cada
    fence posterior (código que contém ``` em strings). Remove só o <think>
    inicial. Sem candidato que compile, devolve o maior bloco (o oráculo acusa
    o erro) ou o texto inteiro se não houver fences.
    """
    texto_limpo = re.sub(r"^\s*<think>.*?</think>", "", texto, count=1, flags=re.S)
    fences = [m for m in re.finditer(r"^```[\w+-]*[ 	]*$", texto_limpo, flags=re.M)]
    candidatos = []
    for i in range(0, len(fences) - 1, 2):
        candidatos.append(texto_limpo[fences[i].end():fences[i + 1].start()])
    if fences:
        for f in fences[1:]:
            candidatos.append(texto_limpo[fences[0].end():f.start()])
        if len(fences) % 2 == 1:  # último bloco sem fechamento (resposta cortada)
            candidatos.append(texto_limpo[fences[-1].end():])
    validos = []
    for c in candidatos:
        try:
            compile(c, "<ia>", "exec")
            validos.append(c)
        except SyntaxError:
            pass
    if validos:
        return max(validos, key=len).strip() + "\n"
    if candidatos:
        return max(candidatos, key=len).strip() + "\n"
    return texto_limpo.strip() + "\n"


INSTRUCOES = (
    "INSTRUÇÕES DE RESPOSTA:\n"
    "- Responda com UM único bloco ```python contendo o módulo COMPLETO do arquivo de saída.\n"
    "- Sem explicações antes ou depois, sem raciocínio escrito, comentários curtos.\n"
    "- Siga a API exata da TAREFA; o TESTE-ORÁCULO precisa passar inteiro.\n"
)


def _corta_fim(texto: str, n: int) -> str:
    if n <= 0:
        return ""
    return texto if len(texto) <= n else "...[cortado]...\n" + texto[-max(0, n - 16):]


def _corta_inicio(texto: str, n: int) -> str:
    if n <= 0:
        return ""
    return texto if len(texto) <= n else texto[:max(0, n - 16)] + "\n...[cortado]..."


def montar_prompt(spec: str, contexto: dict[str, str], oraculo: str, erro_anterior: Optional[str],
                  limite: int = 24000, codigo_anterior: Optional[str] = None) -> str:
    """Monta o prompt: TAREFA, TESTE-ORÁCULO, CONTEXTO <caminho>, CÓDIGO DA TENTATIVA ANTERIOR,
    ERRO DA TENTATIVA ANTERIOR e INSTRUÇÕES.

    spec, oráculo e instruções nunca são truncados. Orçamento do restante (len <= limite):
    erro (fim, até 6000), código anterior (início, até 14000), contexto dividido igualmente
    (início de cada arquivo). Cada caminho de contexto sempre aparece.
    """
    fixo = f"TAREFA:\n{spec}\n\nTESTE-ORÁCULO:\n{oraculo}\n\n"
    cabecalhos = "".join(f"CONTEXTO {c}:\n\n" for c in contexto)
    resto = limite - len(fixo) - len(INSTRUCOES) - len(cabecalhos) - 120
    blocos_finais = ""
    if erro_anterior is not None:
        erro = _corta_fim(erro_anterior, min(6000, max(200, resto // 3)))
        blocos_finais += f"ERRO DA TENTATIVA ANTERIOR:\n{erro}\n\n"
    if codigo_anterior:
        cod = _corta_inicio(codigo_anterior, min(14000, max(0, resto - len(blocos_finais)) * 2 // 3))
        blocos_finais = (f"CÓDIGO DA TENTATIVA ANTERIOR (corrija-o para passar no oráculo; "
                         f"mantenha o que já funciona):\n{cod}\n\n") + blocos_finais
    sobra = max(0, resto - len(blocos_finais))
    por_arquivo = sobra // max(1, len(contexto))
    ctx = "".join(f"CONTEXTO {c}:\n{_corta_inicio(t, por_arquivo)}\n\n" for c, t in contexto.items())
    resultado = fixo + ctx + blocos_finais + INSTRUCOES
    if len(resultado) > limite:  # último recurso: contexto sai, caminhos ficam
        ctx = "".join(f"CONTEXTO {c}:\n[omitido por tamanho]\n\n" for c in contexto)
        resultado = (fixo + ctx + blocos_finais + INSTRUCOES)[:limite]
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

    if modelo.startswith(("nuvem", "gemini:", "openrouter:")):
        from dc.native import ia_nuvem  # trabalhador gratuito da internet (cadeia com troca automática)
        return ia_nuvem.chamar(modelo, prompt, timeout=timeout)
    start_time = time.time()
    
    payload = {
        "model": modelo,
        "temperature": 0.2,
        "max_tokens": 8192,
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
        fim = choices[0].get("finish_reason")
    else:
        content = ""
        fim = None
    
    usage = resposta.get("usage", {})
    tokens_saida = usage.get("completion_tokens", 0)
    
    backend_info = resposta.get("x_no", {})
    backend = backend_info.get("backend", "desconhecido")
    
    return {
        "texto": content,
        "backend": backend,
        "segundos": elapsed,
        "tokens_saida": tokens_saida,
        "cortada": fim == "length",
    }
