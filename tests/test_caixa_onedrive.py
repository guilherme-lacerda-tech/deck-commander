import hashlib
import json
import zipfile

from tools import caixa_onedrive as cx


def _zip(p, arquivos, manifesto=True, extra=None):
    with zipfile.ZipFile(p, "w") as z:
        linhas = []
        for n, c in arquivos.items():
            z.writestr(n, c)
            linhas.append(f"{hashlib.sha256(c.encode()).hexdigest()}  {n}")
        if manifesto:
            z.writestr("MANIFESTO_SHA256.txt", "\n".join(linhas) + "\n")
        for n, c in (extra or {}).items():
            z.writestr(n, c)


OK = {"tarefas.json": "[]", "specs/a.md": "x", "tests/test_a.py": "def test(): pass\n", "LEIA_PRIMEIRO.md": "l"}


def _rodar(pasta, base, relogio, importados):
    return cx.processar_respostas(pasta, base, lambda s: importados.append(s) or 0, agora=lambda: relogio[0])


def test_importa_so_apos_estavel_e_nao_duplica(tmp_path):
    pasta, base = tmp_path / "od", tmp_path / "base"
    pasta.mkdir(); base.mkdir()
    (pasta / "PEDIDO_06_CHATGPT.zip").write_bytes(b"p")
    _zip(pasta / "RESPOSTA_CHATGPT_06_MICROTAREFAS.zip", OK)
    relogio, imp = [10 ** 10], []
    assert _rodar(pasta, base, relogio, imp) == [] and imp == []       # 1º ciclo: só observa
    ev = _rodar(pasta, base, relogio, imp)
    assert ev[0]["estado"] == "importado" and len(imp) == 1
    assert (imp[0] / "specs" / "a.md").exists()
    _zip(pasta / "RESPOSTA_CHATGPT_06_COPIA.zip", dict(OK, **{"NOTA.md": "n"}))  # mesmo pedido, outro zip
    _rodar(pasta, base, relogio, imp)
    ev = _rodar(pasta, base, relogio, imp)
    assert ev[0]["estado"] == "aguardando_analise" and len(imp) == 1
    assert _rodar(pasta, base, relogio, imp) == []                      # ledger: não reprocessa


def test_rejeita_inseguro_manifesto_e_pedido_nao_enviado(tmp_path):
    pasta, base = tmp_path / "od", tmp_path / "base"
    pasta.mkdir(); base.mkdir()
    for n in (7, 8, 9):
        (pasta / f"PEDIDO_0{n}_CHATGPT.zip").write_bytes(b"p")
    _zip(pasta / "RESPOSTA_CHATGPT_07_X.zip", OK, extra={"../fora.txt": "x"})
    _zip(pasta / "RESPOSTA_CHATGPT_08_X.zip", OK, extra={"tests/sobra.py": "x"})   # fora do manifesto
    _zip(pasta / "RESPOSTA_CHATGPT_09_X.zip", dict(OK, **{"correcoes/a.patch": "x"}))
    _zip(pasta / "RESPOSTA_CHATGPT_10_X.zip", OK)
    relogio, imp = [10 ** 10], []
    _rodar(pasta, base, relogio, imp)
    ev = {e["pedido"]: e for e in _rodar(pasta, base, relogio, imp)}
    assert ev[7]["estado"] == "rejeitado" and "inseguro" in ev[7]["motivo"]
    assert ev[8]["estado"] == "rejeitado" and "manifesto" in ev[8]["motivo"]
    assert ev[9]["estado"] == "aguardando_analise"
    assert ev[10]["estado"] == "aguardando_analise" and "não foi enviado" in ev[10]["motivo"]
    assert imp == []


def test_status_resume_fila_e_metricas(tmp_path):
    base, pasta = tmp_path / "base", tmp_path / "od"
    (base / "estado" / "native").mkdir(parents=True); pasta.mkdir()
    fila = [{"etapa": "A", "estado": "CONCLUIDA", "orcamento": {"tipo": "ia_codigo"}, "tentativas": 1},
            {"etapa": "B", "estado": "FALHOU", "orcamento": {}, "tentativas": 4},
            {"etapa": "C-r2", "estado": "EM_EXECUCAO", "recurso_preferido": "ps4", "tentativas": 1},
            {"etapa": "C", "estado": "FALHOU", "tentativas": 4}]
    (base / "estado" / "native" / "fila.json").write_text(json.dumps(fila))
    (base / "metricas.jsonl").write_text(json.dumps({"tipo": "ia_local", "equipamento": "ps4", "modelo": "ps4-9b",
                                                     "passou": True, "inferencia_s": 3600}) + "\n")
    (pasta / "PEDIDO_06_CHATGPT.zip").write_bytes(b"p")
    s = cx.montar_status(base, pasta, True, True)
    assert "ps4: C-r2" in s and "- A" in s and "- B" in s and "- C\n" not in s
    assert "ps4 · ps4-9b: 1 / 1 / 1.0 h" in s and "PEDIDO_06_CHATGPT.zip" in s
