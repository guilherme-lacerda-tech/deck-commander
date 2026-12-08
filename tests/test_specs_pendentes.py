import json

from tools import specs_pendentes as sp


def _prep(tmp_path, base_etapa="M02-12-dds"):
    (tmp_path / "specs").mkdir()
    (tmp_path / "specs" / f"{base_etapa}.md").write_text("velha", encoding="utf-8")
    nova = tmp_path / "nova.md"
    nova.write_text("revisada", encoding="utf-8")
    (tmp_path / "specs" / "_specs_pendentes.json").write_text(
        json.dumps([{"base": base_etapa, "origem": str(nova)}]), encoding="utf-8")
    return tmp_path / "specs" / f"{base_etapa}.md"


def test_adia_quando_refacao_em_execucao(tmp_path):
    alvo = _prep(tmp_path)
    feitos = sp.aplicar(tmp_path, [{"etapa": "M02-12-dds-r2", "estado": "EM_EXECUCAO"}])
    assert feitos == [] and alvo.read_text(encoding="utf-8") == "velha"


def test_aplica_quando_ociosa_e_guarda_backup(tmp_path):
    alvo = _prep(tmp_path)
    feitos = sp.aplicar(tmp_path, [{"etapa": "M02-12-dds", "estado": "FALHOU"}])
    assert feitos == ["M02-12-dds"]
    assert alvo.read_text(encoding="utf-8") == "revisada"
    assert (tmp_path / "specs" / "_antes_revisao" / alvo.name).read_text(encoding="utf-8") == "velha"
    assert json.loads((tmp_path / "specs" / "_specs_pendentes.json").read_text(encoding="utf-8")) == []
