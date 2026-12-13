"""Trabalhador de nuvem gratuito: Gemini (cota grátis) e OpenRouter (só modelos :free).

Garantias:
  * custo zero: OpenRouter só aceita ids terminados em ':free' (ou o roteador openrouter/free) e a conta é
    is_free_tier sem crédito; Gemini usa a cota gratuita da chave do AI Studio;
  * privacidade: recusa prompt com caminho pessoal do Windows, e-mail/telefone do dono ou bytes binários;
    só código/especificação do nosso repositório e de projetos abertos podem sair;
  * limite/erro de um provedor -> próximo da cadeia (não gasta tentativa da tarefa à toa).
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request

CADEIA = ["gemini:gemini-3.5-flash", "openrouter:nvidia/nemotron-3-ultra-550b-a55b:free",
          "openrouter:google/gemma-4-31b-it:free", "openrouter:openrouter/free"]
# Genérico (o repositório é público: nada de dado real aqui). Termos do dono ficam só no PC, um por linha, em
# ~/.config/deck-commander/termos_privados.txt.
# e-mail: decorador Python escapado ("\\n@pytest.mark.parametrize") NÃO é e-mail — o falso positivo bloqueou o
# planejamento de 3 critérios em 13/12 (6 "recusas" cada, sem nenhuma inferência)
_PROIBIDO = re.compile(r"[A-Za-z]:\\+Users\\+|/home/[a-z_][\w-]*/|"
                       r"[\w.+-]+@(?!(?:pytest|functools|dataclasses|contextlib|typing|abc|unittest|staticmethod|classmethod|property)\b)[\w-]+\.[\w.]+|"
                       r"\(?\b\d{2}\)?\s?9\d{4}-?\d{4}\b|\x00", re.I)  # \x00 = byte nulo real (binário), não o texto


def _termos_privados() -> list[str]:
    from pathlib import Path
    f = Path.home() / ".config" / "deck-commander" / "termos_privados.txt"
    try:
        return [t.strip().lower() for t in f.read_text(encoding="utf-8").splitlines() if t.strip()]
    except OSError:
        return []
_pausa: dict[str, float] = {}  # provedor:modelo -> até quando evitar (após 429)


def _chave(provedor: str) -> str:
    from dc import cloud_credentials as cc
    k = cc.load(provedor)
    if k.strip().startswith("{"):
        f = json.loads(k)["fields"]
        k = f.get("api_key") or next(iter(f.values()))
    return k


def _post(url: str, corpo: dict, headers: dict, timeout: float) -> dict:
    req = urllib.request.Request(url, data=json.dumps(corpo).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _gemini(modelo: str, prompt: str, timeout: float) -> dict:
    j = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent",
              {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
               "generationConfig": {"temperature": 0.2, "maxOutputTokens": 16384}},
              {"x-goog-api-key": _chave("gemini")}, timeout)
    cand = (j.get("candidates") or [{}])[0]
    texto = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []))
    return {"texto": texto, "cortada": cand.get("finishReason") == "MAX_TOKENS",
            "tokens_saida": j.get("usageMetadata", {}).get("candidatesTokenCount", 0)}


def _openrouter(modelo: str, prompt: str, timeout: float) -> dict:
    if not (modelo.endswith(":free") or modelo == "openrouter/free"):
        raise PermissionError(f"modelo pago recusado: {modelo}")
    j = _post("https://openrouter.ai/api/v1/chat/completions",
              {"model": modelo, "temperature": 0.2, "max_tokens": 16384,
               "messages": [{"role": "user", "content": prompt}]},
              {"Authorization": "Bearer " + _chave("openrouter"), "X-Title": "Deck Commander (local)"}, timeout)
    ch = (j.get("choices") or [{}])[0]
    return {"texto": ch.get("message", {}).get("content") or "", "cortada": ch.get("finish_reason") == "length",
            "tokens_saida": j.get("usage", {}).get("completion_tokens", 0)}


def verificar_prompt(prompt: str) -> None:
    if len(prompt) > 400_000:
        raise ValueError("prompt grande demais para enviar à nuvem")
    if _PROIBIDO.search(prompt) or any(t in prompt.lower() for t in _termos_privados()):
        raise PermissionError("prompt contém dado pessoal/caminho local; não enviado à nuvem")


def chamar(modelo: str, prompt: str, *, timeout: float = 600, **_k) -> dict:
    """modelo = 'nuvem:auto' (cadeia inteira) ou 'gemini:<m>' / 'openrouter:<m>'."""
    verificar_prompt(prompt)
    cadeia = CADEIA if modelo in ("nuvem:auto", "nuvem") else [modelo] + [m for m in CADEIA if m != modelo]
    erros = []
    for alvo in cadeia:
        if _pausa.get(alvo, 0) > time.time():
            continue
        prov, nome = alvo.split(":", 1)
        t0 = time.time()
        try:
            r = (_gemini if prov == "gemini" else _openrouter)(nome, prompt, min(timeout, 600))
            if not r["texto"].strip():
                raise ValueError("resposta vazia")
            return {**r, "backend": alvo, "segundos": time.time() - t0}
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                _pausa[alvo] = time.time() + (900 if e.code == 429 else 120)
            erros.append(f"{alvo}: HTTP {e.code}")
        except PermissionError:
            raise
        except Exception as e:  # noqa: BLE001 - tenta o próximo provedor
            erros.append(f"{alvo}: {type(e).__name__}: {str(e)[:120]}")
    raise RuntimeError("nenhum provedor gratuito respondeu: " + " | ".join(erros))
