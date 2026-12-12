import pytest
from dc import deck_ajustes as m
def test_policy():
 assert m.recomendar('PS4','gpu','reprovado')==['otimizar_codigo']
 assert m.recomendar('PS3','gpu','reprovado',True)==['reduzir_sombras_seletivamente','reduzir_resolucao_seletivamente']
 assert m.recomendar('PS2','gpu','reprovado')==['reduzir_melhorias_opcionais']
 assert m.recomendar('PS4','gpu','aprovado_cena')==['preservar']
