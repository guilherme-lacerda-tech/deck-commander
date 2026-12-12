import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.stfs_multibloco import listar
    import inspect, pathlib, tempfile
    _src = "import struct as s\nimport pytest\nfrom dc import stfs_multibloco as m\nB=4096\ndef fixture(p):\n    b=bytearray(10*B);b[:4]=b'LIVE';s.pack_into('>I',b,0x340,4*B);b[0x379]=0x24;b[0x37b]=1;s.pack_into('<H',b,0x37c,2);b[0x37e:0x381]=(2).to_bytes(3,'little');b[4*B+2*24+21:4*B+2*24+24]=(4).to_bytes(3,'big');b[4*B+4*24+21:4*B+4*24+24]=b'\\xff'*3\n    def rec(o,name,flags,parent,size,start):\n        b[o:o+len(name)]=name;b[o+40]=flags|len(name);b[o+47:o+50]=start.to_bytes(3,'little');s.pack_into('>HI',b,o+50,parent,size)\n    rec(7*B+64,b'd',128,65535,0,0);rec(9*B+128,b'f',0,1,10,8);p.write_bytes(b);return p\ndef test_chain(tmp_path):\n    p=fixture(tmp_path/'x');assert m.listar(p)==[dict(nome='d',diretorio=True,tamanho=0,bloco=0),dict(nome='d/f',diretorio=False,tamanho=10,bloco=8)]\ndef test_cycle(tmp_path):\n    p=fixture(tmp_path/'x');b=bytearray(p.read_bytes());b[4*B+2*24+21:4*B+2*24+24]=(2).to_bytes(3,'big');p.write_bytes(b)\n    with pytest.raises(ValueError):m.listar(p)\ndef test_truncado(tmp_path):\n    p=fixture(tmp_path/'x');p.write_bytes(p.read_bytes()[:-1]);\n    with pytest.raises(ValueError):m.listar(p)\n"
    _ns = {}
    exec(compile(_src, '<oraculo importado test_m03_stfs_multibloco.py>', 'exec'), _ns)
    _f = _ns['test_chain']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})
