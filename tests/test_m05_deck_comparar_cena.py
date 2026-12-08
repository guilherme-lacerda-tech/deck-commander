import pytest
from dc import deck_comparar_cena as m
def test_diff():
 a=dict(cena='navio',hardware='deck',config_base='15W',stats=dict(media=60,low1=55,p99_ms=18));b=dict(a,stats=dict(media=65,low1=50,p99_ms=17))
 assert m.comparar(a,b)==dict(delta_media=5,delta_low1=-5,delta_p99_ms=-1,regressao=True)
 with pytest.raises(ValueError):m.comparar(a,dict(b,cena='menu'))
