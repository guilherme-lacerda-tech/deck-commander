import pytest
from dc import motor_ps2_cena as m

def exemplo():return dict(cena='combate',state='states/navio.state',replay='replays/navio.pad',frames=4201,rtc=1700000000,aquecimento=600,expect={'buttons':['cross'],'sticks':[0]})

def test_cena():
    c=exemplo();c['press']=[dict(frame=80,buttons=['a','start'],duration=4)];a=m.argv(c);assert a[:8]==['--frames','4201','--rtc','1700000000','--load-state','states/navio.state','--replay','replays/navio.pad'];assert a[8:]==['--press','80:a+start:4'];assert [r['run_id'] for r in m.repeticoes(c,'navio')]==['navio-1','navio-2','navio-3']
    c['axis']=['80:lx:100:4']
    with pytest.raises(ValueError):m.argv(c)
    assert m.argv(c,axis_revisado=True)[-2:]==['--axis','80:lx:100:4']
@pytest.mark.parametrize('bad',[{'state':'../save'},{'replay':'/tmp/pad'},{'rtc':True},{'frames':0},{'press':[dict(frame=4200,buttons=['a'],duration=2)]}])
def test_bad(bad):
    with pytest.raises(ValueError):m.validar(dict(exemplo(),**bad))
