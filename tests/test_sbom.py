"""SBOM (OE-17-21/22): leitura das dependências e da resposta do OSV."""
import importlib.util
import io
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("sbom", Path(__file__).resolve().parents[1] / "tools/sbom.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)


def test_leituras():
    assert S.pypi("qrcode==8.2\npytest==9.2.0\n-e git+x\n") == [("qrcode", "8.2"), ("pytest", "9.2.0")]
    assert ("androidx.activity:activity-compose", "1.10.1") in S.maven('implementation("androidx.activity:activity-compose:1.10.1")')
    assert S.npm('{"dependencies": {"@decky/api": "^1.1.2"}}') == [("@decky/api", "1.1.2")]


def test_osv():
    class R(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    resp = {"results": [{}, {"vulns": [{"id": "GHSA-x"}]}]}
    r = S.osv([("PyPI", "a", "1"), ("PyPI", "b", "2")], abrir=lambda req, timeout: R(json.dumps(resp).encode()))
    assert r == {("PyPI", "a", "1"): [], ("PyPI", "b", "2"): ["GHSA-x"]}
