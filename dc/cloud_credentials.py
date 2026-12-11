"""Cofre local DPAPI para integrações cloud do Deck Commander.

O módulo não conhece nem exibe o valor de uma chave.  Cada segredo fica em um
arquivo binário protegido pela DPAPI do usuário Windows corrente; o manifesto
ao lado contém somente estado operacional que pode ser mostrado em relatórios.
"""
from __future__ import annotations

import base64
import ctypes
import json
import os
import re
import time
from pathlib import Path


PROVIDERS = {
    "groq": {"label": "Groq", "models_url": "https://api.groq.com/openai/v1/models"},
    "gemini": {"label": "Google AI Studio / Gemini", "models_url": "https://generativelanguage.googleapis.com/v1beta/models"},
    "openrouter": {"label": "OpenRouter", "models_url": "https://openrouter.ai/api/v1/models"},
    "cloudflare": {"label": "Cloudflare Workers AI", "models_url": "https://api.cloudflare.com/client/v4/accounts"},
    "kaggle": {"label": "Kaggle", "models_url": "https://www.kaggle.com/api/v1/models/list"},
    "modal": {"label": "Modal", "models_url": "https://api.modal.com"},
    "lightning": {"label": "Lightning AI", "models_url": "https://lightning.ai"},
    "paperspace": {"label": "Paperspace", "models_url": "https://api.paperspace.com"},
    "colab": {"label": "Google Colab", "models_url": "https://colab.research.google.com"},
    "huggingface": {"label": "Hugging Face", "models_url": "https://huggingface.co/api/models"},
}


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]


def vault_dir() -> Path:
    base = os.environ.get("DC_CLOUD_VAULT_DIR") or os.path.join(os.environ.get("LOCALAPPDATA", str(Path.home())), "DeckCommander", "cloud-secrets")
    p = Path(base)
    p.mkdir(parents=True, exist_ok=True)
    return p


def _provider(provider: str) -> str:
    key = provider.strip().lower().replace(" ", "")
    if key not in PROVIDERS:
        raise ValueError(f"provedor não suportado: {provider}")
    return key


def _dpapi(data: bytes, protect: bool) -> bytes:
    if os.name != "nt":
        raise RuntimeError("cofre cloud DPAPI requer Windows")
    buf = ctypes.create_string_buffer(data, len(data))
    source = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)))
    destination = _Blob()
    api = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    if not api(ctypes.byref(source), None, None, None, None, 0, ctypes.byref(destination)):
        raise RuntimeError("DPAPI falhou")
    try:
        return ctypes.string_at(destination.pbData, destination.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(destination.pbData)


def _secret_path(provider: str) -> Path:
    return vault_dir() / f"{_provider(provider)}.dpapi"


def _meta_path(provider: str) -> Path:
    return vault_dir() / f"{_provider(provider)}.json"


def store(provider: str, secret: str) -> Path:
    key = _provider(provider)
    if not secret or not secret.strip():
        raise ValueError("credencial vazia")
    path = _secret_path(key)
    path.write_bytes(_dpapi(secret.encode("utf-8"), True))
    recovered = load(key)
    if recovered != secret:
        raise RuntimeError("a recuperação DPAPI não conferiu")
    meta = {"schema": "deck-commander.cloud-secret.v1", "provider": key, "stored_at": time.time(),
            "owner": os.environ.get("USERNAME", ""), "dpapi": True, "recoverable": True,
            "authentication": "not-tested", "cost_guard": "free-only"}
    _meta_path(key).write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load(provider: str) -> str:
    path = _secret_path(provider)
    if not path.is_file():
        return ""
    return _dpapi(path.read_bytes(), False).decode("utf-8")


def update_status(provider: str, **updates) -> dict:
    key = _provider(provider)
    p = _meta_path(key)
    data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"provider": key}
    data.update(updates)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def status(provider: str) -> dict:
    key = _provider(provider)
    path, meta = _secret_path(key), _meta_path(key)
    data = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else {"provider": key}
    data.update({"secret_file_exists": path.is_file(), "meta_file_exists": meta.is_file(), "secret_path": str(path),
                 "recoverable": bool(path.is_file() and load(key))})
    return data


def redact(value: str) -> str:
    return re.sub(r".{1,}", "***", value) if value else ""
