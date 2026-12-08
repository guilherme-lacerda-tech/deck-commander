import pytest
from dc import relatorio_reuso_v2 as m
def test_report():
    p=dict(jogo='sotc',estado='identidade_pendente',exatas=[],candidatas=[],novas=[],faltam=['identidade_exata']);r=m.relatar([p]);assert '## sotc' in r and 'Exatas: 0' in r and 'identidade_exata' in r and '## gow2' not in r
    with pytest.raises(ValueError):m.relatar([p,p])
