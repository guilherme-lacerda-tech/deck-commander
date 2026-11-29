"""Diário e resumo semanal (2.0 §28 / melhoria 6): só dado medido."""
import json
from datetime import datetime

from dc import diario
from dc.paths import get_paths


def _ts(s):
    return datetime.fromisoformat(s).timestamp()


def test_resumo_usa_sessoes_medidas(tmp_path, monkeypatch):
    monkeypatch.setenv("DC_BACKUP_DIR", str(tmp_path / "sem-backup"))  # no Deck a variável aponta para backups reais
    p = get_paths(tmp_path).ensure()
    (p.data / "launch-map.json").write_text(json.dumps({"ps2-dmc3": {"title": "Devil May Cry 3"},
                                                         "gba-ang": {"title": "Anguna"}}))
    (p.logs / "launch.log").write_text(
        "2026-11-25T20:00:00+00:00 lançando ps2-dmc3: pcsx2\n"
        "2026-11-25T21:30:00+00:00 sessão ps2-dmc3: 5400 s\n"
        "2026-11-26T10:00:00+00:00 lançando gba-ang: retroarch\n"
        "2026-11-01T10:00:00+00:00 sessão ps2-dmc3: 9999 s\n", encoding="utf-8")  # fora da semana
    (p.data / "estados-jogos.json").write_text(json.dumps({"k": {"titulo": "Okami", "estado": "zerado",
                                                                 "em": _ts("2026-11-27T10:00:00+00:00")}}))
    r = diario.resumo(p, agora=_ts("2026-11-29T20:00:00+00:00"))
    assert "Jogou 2 jogo(s), 1 h 30 min medidas" in r
    assert "• Devil May Cry 3 — 1 h 30 min" in r and "• Anguna — aberto 1x" in r
    assert "Zerados: Okami" in r and "Backup: nenhum encontrado" in r


def test_manda_uma_vez_por_semana_no_dia_certo(tmp_path):
    p = get_paths(tmp_path).ensure()
    dom_20h = _ts("2026-11-29T20:05:00")  # domingo
    assert not diario.hora_de_mandar(p, _ts("2026-11-29T19:00:00"))  # antes da hora: a semana anterior já passou de 3 dias
    assert diario.hora_de_mandar(p, dom_20h)
    diario.marcar_enviado(p, dom_20h)
    assert not diario.hora_de_mandar(p, dom_20h + 3600)
    assert diario.hora_de_mandar(p, _ts("2026-12-07T09:00:00"))  # Deck desligado no domingo: manda na segunda
    diario.definir(p, ligado=False)
    assert not diario.hora_de_mandar(p, _ts("2026-12-13T20:05:00"))
