"""Modelo de comparação justa: mesma cena para port automático e comunitário."""
from __future__ import annotations

from dataclasses import asdict, dataclass

METRICAS = ("fps_medio", "fps_1pct_low", "fps_01pct_low", "frametime_p99_ms", "stutters", "audio", "saves", "controles", "traducao_dublagem_preservada")


@dataclass(frozen=True)
class Medicao:
    cena: str
    fps_medio: float
    fps_1pct_low: float
    fps_01pct_low: float
    frametime_p99_ms: float
    stutters: int
    audio: bool
    saves: bool
    controles: bool
    traducao_dublagem_preservada: bool


def comparar(automatico: Medicao, comunidade: Medicao) -> dict:
    if automatico.cena != comunidade.cena:
        raise ValueError("comparação recusada: as medições devem usar a mesma cena")
    auto, com = asdict(automatico), asdict(comunidade)
    return {"cena": automatico.cena, "automatico": auto, "comunidade": com,
            "diferencas": {m: auto[m] - com[m] if isinstance(auto[m], (int, float)) and not isinstance(auto[m], bool) else auto[m] == com[m] for m in METRICAS}}
