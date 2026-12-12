import pytest
from dc import fabrica_html as m
def test_escape():
 h=m.renderizar(dict(fila={'<script>':2},por_equipamento={'<x>':dict(tentativas=3,aprovadas=2,segundos=4,tokens=5)},concluidas_unicas=1,linhas_invalidas=0));assert '<script>' not in h and '&lt;script&gt;' in h and '&lt;x&gt;' in h and '<table>' in h and '<td>3</td>' in h
def test_write(tmp_path):
 f,p,d=tmp_path/'f',tmp_path/'m',tmp_path/'r.html';f.write_text('[]');m.escrever(f,p,d);assert 'Deck Commander' in d.read_text(encoding='utf8');old=d.read_bytes()
 with pytest.raises(FileExistsError):m.escrever(f,p,d)
 assert d.read_bytes()==old
