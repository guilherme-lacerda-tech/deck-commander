import pytest
from dc import handler_port as m
def test_port(tmp_path):
    r=tmp_path/'r';(r/'scripts').mkdir(parents=True);(r/'scripts/port.sh').write_text('exit 99');i=tmp_path/'game space.iso';i.touch()
    assert m.comando('gow1',i,r)==dict(cwd=str(r.resolve()),argv=['bash','scripts/port.sh','gow1',str(i.resolve()),'--native-only'])
    with pytest.raises(ValueError):m.comando('x;echo',i,r)
    with pytest.raises(ValueError):m.comando('gow1',tmp_path/'absent.iso',r)
