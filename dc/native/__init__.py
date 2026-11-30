"""Infraestrutura isolada do Commander Native Engine.

Este pacote não instala, baixa ou executa jogos. Ele registra trabalho e
evidências para que builds autorizadas possam ser auditadas depois.
"""
from .estado import EstadoProjeto

__all__ = ["EstadoProjeto"]
