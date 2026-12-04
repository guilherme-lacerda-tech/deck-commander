import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "native_metricas", Path(__file__).parents[1] / "tools/native/resumir_metricas.py"
)
metrics = importlib.util.module_from_spec(spec)
spec.loader.exec_module(metrics)


def test_csv_sintetico_com_outliers_e_metadados(tmp_path):
    path = tmp_path / "synthetic.csv"
    times = [10] * 990 + [40] * 9 + [100]
    path.write_text(
        "os,cpu,gpu\nLinux,CPU,GPU\nfps,frametime,cpu_load,gpu_load,cpu_temp,gpu_temp,cpu_power,gpu_power\n"
        + "".join(f"60,{ft},20,80,60,65,6,8\n" for ft in times), encoding="utf-8"
    )
    r = metrics.summarize(path)
    assert r["frames"] == 1000
    assert r["fps_average"] == pytest.approx(1000000 / 10360)
    assert r["fps_1_percent_low"] == pytest.approx(10000 / 460)
    assert r["fps_0_1_percent_low"] == 10
    assert r["frametime_p99_ms"] == 10
    assert r["seconds_below_50_fps"] == pytest.approx(0.46)
    assert r["sensors_time_weighted_average"]["gpu_power"] == 8


def test_csv_truncado_nao_inventa_quadros(tmp_path):
    path = tmp_path / "crash.csv"
    path.write_text("fps,frametime\n50,20\n60,nan\n60,0\n60,-1\n60,\n", encoding="utf-8")
    r = metrics.summarize(path)
    assert r["frames"] == 1
    assert r["invalid_rows"] == 4
    assert r["seconds_below_50_fps"] == 0


def test_sem_medicao_falha_explicitamente(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("fps,frametime\n", encoding="utf-8")
    with pytest.raises(ValueError, match="sem quadros"):
        metrics.summarize(path)
