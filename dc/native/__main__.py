"""CLI local do Native Engine: apenas estado, fila e evidências."""
from __future__ import annotations

import argparse
import json

from ..paths import get_paths
from . import catalogo, evidencias, fila
from .comparacao import Medicao, comparar
from .relatorio import gerar as gerar_relatorio


def _imprimir(valor) -> None:
    print(json.dumps(valor, ensure_ascii=False, indent=2, default=str))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dc.native")
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("status")
    pedir = sub.add_parser("pedir"); pedir.add_argument("projeto"); pedir.add_argument("edicao"); pedir.add_argument("etapa"); pedir.add_argument("--prioridade", type=int, default=0); pedir.add_argument("--comando", dest="argv", nargs=argparse.REMAINDER)
    sub.add_parser("tarefas")
    for nome in ("pausar", "retomar", "cancelar"):
        p = sub.add_parser(nome); p.add_argument("tarefa_id")
    ev = sub.add_parser("evidencias"); ev.add_argument("projeto"); ev.add_argument("--tipo"); ev.add_argument("--comando", default=""); ev.add_argument("--saida", default="")
    comp = sub.add_parser("comparar"); comp.add_argument("automatico_json"); comp.add_argument("comunidade_json")
    sub.add_parser("relatorio")
    video = sub.add_parser("video-evidencia"); video.add_argument("cache_json")
    worker = sub.add_parser("worker"); worker.add_argument("--id", default="native-cli")
    args = parser.parse_args(argv); paths = get_paths().ensure()
    if args.comando == "status": _imprimir(catalogo.listar(paths))
    elif args.comando == "pedir": _imprimir(fila.pedir(paths, args.projeto, args.edicao, args.etapa, prioridade=args.prioridade, comando=args.argv))
    elif args.comando == "tarefas": _imprimir(fila.listar(paths))
    elif args.comando == "pausar": _imprimir(fila.pausar(paths, args.tarefa_id))
    elif args.comando == "retomar": _imprimir(fila.retomar(paths, args.tarefa_id))
    elif args.comando == "cancelar": _imprimir(fila.cancelar(paths, args.tarefa_id))
    elif args.comando == "evidencias":
        _imprimir(evidencias.registrar(paths, args.projeto, args.tipo, args.comando, args.saida) if args.tipo else evidencias.listar(paths, args.projeto))
    elif args.comando == "relatorio":
        print(gerar_relatorio(paths))
    elif args.comando == "video-evidencia":
        from .processamento_video import registrar_arquivo
        _imprimir(registrar_arquivo(paths, args.cache_json))
    elif args.comando == "worker":
        from .worker import rodada
        _imprimir(rodada(paths, args.id))
    else:
        _imprimir(comparar(Medicao(**json.loads(args.automatico_json)), Medicao(**json.loads(args.comunidade_json))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
