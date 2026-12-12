import pytest
from dc import hud_estatisticas as m
def test_stats():
 a=[dict(fps=60,frametime=16) for _ in range(98)]+[dict(fps=40,frametime=40),dict(fps=20,frametime=50)]
 assert m.calcular(a)==dict(n=100,media=59.4,low1=20,low01=20,p99_ms=40,stutters=2)
 with pytest.raises(ValueError):m.calcular([])
