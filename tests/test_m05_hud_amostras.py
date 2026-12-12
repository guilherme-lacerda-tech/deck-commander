import pytest
from dc import hud_amostras as m
def test_csv(tmp_path):
 p=tmp_path/'hud.csv';p.write_text('os,cpu\nLinux,AMD\nfps,frametime,gpu_load,elapsed\n60,16.6,85,1000000\nNaN,16,90,2\n30,33,99\n61,16.4,,2000000\n')
 assert m.ler(p)==[dict(fps=60,frametime=16.6,gpu_load=85,cpu_load=None,elapsed_ns=1000000),dict(fps=61,frametime=16.4,gpu_load=None,cpu_load=None,elapsed_ns=2000000)]
