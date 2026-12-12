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

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.ps4.log_runtime import analisar
    r = analisar('[Lib.Pad] <Info> pad.cpp:5 scePadBar: STUB\n[Lib.Kernel] <Error> m.cpp:10 sceKernelFoo: unimplemented\n[Lib.Kernel] <Error> m.cpp:11 sceKernelFoo: Not Implemented\n[Lib.A] <Info> a.cpp:1 sceA: ok\n')
    assert [tuple(x) for x in r['nao_implementadas']] == [('sceKernelFoo', 2), ('scePadBar', 1)]

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.ps4.log_runtime import analisar
    r = analisar('[A] <Info> a.cpp:1 f: ok\n[Core] <Critical> emu.cpp:1 Run: crash at 0x1\n[Core] <Critical> emu.cpp:2 Run: segundo\n')
    assert r['fatal'] == '[Core] <Critical> emu.cpp:1 Run: crash at 0x1'
    assert analisar('[A] <Info> a.cpp:1 f: ok')['fatal'] is None
