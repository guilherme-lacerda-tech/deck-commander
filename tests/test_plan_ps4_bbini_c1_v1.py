import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps4.bbport_ini import mesclar
    from dc.ps4.bbport_ini import ler
    assert ler('# c\n[geral]\noutput_res = 1920x1080\n; x\nfoo=1\nfoo=2\n\n') == {'output_res': '1920x1080', 'foo': '2'}
