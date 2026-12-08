def avaliar(log,metadados,*,ler=None,calcular=None,gate=None):
    if ler is None:from dc.hud_amostras import ler
    if calcular is None:from dc.hud_estatisticas import calcular
    if gate is None:from dc.deck_gate_cena import avaliar as gate
    s=calcular(ler(log));return dict(estatisticas=s,gate=gate(s,metadados))
