import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps4.log_runtime import analisar
    LOG = ('[Lib.GnmDriver] <Warning> gnmdriver.cpp:120 sceGnmSubmitDone: called\n[Lib.Kernel] <Error> memory.cpp:10 sceKernelFoo: unimplemented\n'
           '[Lib.Kernel] <Error> memory.cpp:11 sceKernelFoo: Unimplemented flag\n[Lib.Pad] <Info> pad.cpp:5 scePadBar: STUB\n\nlixo sem formato\n'
           '[Core] <Critical> emu.cpp:1 Run: crash at 0x1\n')
    r = analisar(LOG)
    assert r['por_nivel'] == {'Warning': 1, 'Error': 2, 'Info': 1, 'Critical': 1}
    assert r['por_classe'] == {'Lib.GnmDriver': 1, 'Lib.Kernel': 2, 'Lib.Pad': 1, 'Core': 1}
