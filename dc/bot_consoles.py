from __future__ import annotations

from pathlib import Path


def responder(console: str, args: list[str], estado: dict) -> dict:
    if console.lower() not in ("ps4", "ps3"):
        raise ValueError(f"Console inválido: {console}")

    subcomando = args[0].lower() if args else None

    if console.lower() == "ps4":
        if subcomando is None or subcomando == "status":
            build = estado.get("ps4_build")
            if build == "pronto":
                texto = "PS4: pronto"
            elif build == "compilando":
                texto = "PS4: compilando"
            elif build == "falhou":
                texto = "PS4: falhou"
            else:
                texto = "PS4: não iniciado"

            if "ps4_erro" in estado:
                texto += f" | Erro: {estado['ps4_erro']}"
            if "ps4_nivel" in estado:
                texto += f" | Nível: {estado['ps4_nivel']}"

            jogos = estado.get("jogos_ps4", [])
            if jogos:
                linhas = [f"{j['titulo']} ({j['id']})" for j in jogos]
                texto += "\n" + "\n".join(linhas)

            return {"texto": texto, "acao": None}
        elif subcomando == "qualidade":
            if len(args) < 2:
                return {"texto": "Uso: qualidade <nivel>", "acao": None}
            nivel = args[1].lower()
            if nivel in ("alta", "medio", "baixo", "minimo"):
                return {
                    "texto": f"PS4: qualidade {nivel}",
                    "acao": {"tipo": "qualidade", "console": "ps4", "nivel": nivel},
                }
            return {"texto": "Uso: qualidade <nivel>", "acao": None}
        elif subcomando == "jogos":
            jogos = estado.get("jogos_ps4", [])
            if not jogos:
                return {"texto": "PS4: nenhum jogo", "acao": None}
            linhas = [f"{j['titulo']} ({j['id']})" for j in jogos]
            return {"texto": "PS4:\n" + "\n".join(linhas), "acao": None}
        else:
            return {"texto": "Uso: status | qualidade <nivel> | jogos", "acao": None}

    elif console.lower() == "ps3":
        if subcomando is None or subcomando == "status":
            cobertura = estado.get("ps3_cobertura")
            if isinstance(cobertura, (int, float)):
                texto = f"PS3: {round(cobertura * 100)}%"
            else:
                texto = "PS3: sem medição"
            return {"texto": texto, "acao": None}
        else:
            return {"texto": "Uso: status", "acao": None}


def responder_comando_console(
    console: str,
    args: list[str],
    estado: dict | None = None,
    roms_root: Path | str | None = None,
    exp: Path | str | None = None,
) -> dict:
    from dc import consoles_estado

    if estado is None:
        kw = {}
        if roms_root is not None:
            kw["roms_root"] = Path(roms_root)
        if exp is not None:
            kw["exp"] = Path(exp)
        estado = consoles_estado.estado(**kw)
    resposta = responder(console, args, estado)
    if exp is not None and resposta.get("acao") is not None:
        consoles_estado.aplicar(resposta["acao"], Path(exp))
    return resposta
