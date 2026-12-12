"""Fila nativa usada por várias threads do worker ao mesmo tempo: nenhuma perda e nenhuma reserva dupla."""
import threading
from types import SimpleNamespace

from dc.native import fila


def test_threads_reservam_sem_duplicar(tmp_path):
    paths = SimpleNamespace(state=tmp_path)
    for i in range(30):
        fila.pedir(paths, "dc", "x", f"e{i}")
    pegas, erros = [], []

    def trabalhar(n):
        try:
            while (t := fila.reservar(paths, f"w{n}")):
                pegas.append(t["id"])
                fila.concluir(paths, t["id"], f"w{n}")
        except Exception as e:  # noqa: BLE001
            erros.append(e)
    ts = [threading.Thread(target=trabalhar, args=(n,)) for n in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not erros and len(pegas) == 30 == len(set(pegas))
    assert {t["estado"] for t in fila.listar(paths)} == {fila.CONCLUIDA}
