import struct as s
import json, zlib, hashlib
import pytest
from dc import obj_resumo as m
def test_mesh(tmp_path):
    p=tmp_path/'m';p.write_text('mtllib /does/not/exist.mtl\nv 0 0 0\nv 2 -1 0\nv 0 3 5\nv -2 1 0\nvt 0 0\nvn 0 0 1\nusemtl red\nf 1/1/1 2/1/1 3/1/1 4/1/1 # quad\nusemtl blue\nf -1//1 -2//1 -3//1\nusemtl red\n');assert m.resumir(p)==dict(vertices=4,normais=1,uvs=1,faces=2,triangulos_estimados=3,bounds=[[-2,-1,0],[2,3,5]],materiais=['red','blue'])
@pytest.mark.parametrize('line',['v nan 0 0','f 1 1 0','f -2 1 1','f 1/1 1 1'])
def test_bad(tmp_path,line):
    p=tmp_path/'m';p.write_text('v 0 0 0\n'+line)
    with pytest.raises(ValueError):m.resumir(p)
