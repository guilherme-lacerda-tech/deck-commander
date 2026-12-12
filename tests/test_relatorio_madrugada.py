import json

from dc.native import relatorio_madrugada as r


def test_relatorio_so_com_evidencia(tmp_path):
    base = tmp_path / "b"; (base / "planejamento").mkdir(parents=True)
    (base / "metricas.jsonl").write_text("\n".join(json.dumps(m) for m in [
        {"tipo": "ia_local", "equipamento": "ps4", "ts": 1000, "etapa": "PLAN-X-C1", "modelo": "ps4-27b", "passou": True, "inferencia_s": 120},
        {"tipo": "ia_local", "equipamento": "ollama", "ts": 1100, "etapa": "PLAN-Y-C1", "modelo": "q", "passou": False, "inferencia_s": 60},
        {"tipo": "heartbeat", "ts": 1200}]) + "\n", "utf-8")
    (base / "pendencias_dono.md").write_text("- dump X", "utf-8")
    copia = tmp_path / "copia.md"
    (base / "relatorio.json").write_text(json.dumps({"copia": str(copia), "desde": 900}), "utf-8")
    t = r.gerar(base, tmp_path, agora=2000)
    assert "ps4: 1 inferências, 1 aprovadas, 2 min" in t and "ollama: 1 inferências, 0 aprovadas" in t
    assert "PLAN-X-C1" in t and "PLAN-Y-C1" in t and "- dump X" in t
    assert copia.read_text("utf-8") == t and (base / "RESULTADO_MADRUGADA.md").is_file()
