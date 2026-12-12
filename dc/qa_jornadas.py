"""Equipe de qualidade do Commander (pedido 12/12): jornadas REAIS de usuário contra o backend de verdade.

Não são testes unitários: cada jornada usa as mesmas rotas que o app Android, a Web e o Deck chamam
(api.rotear / commander_web), com o catálogo, a biblioteca e a rede reais. Só leitura: nenhuma jornada baixa,
instala, apaga ou manda mensagem a ninguém (pesquisas no Telegram ficam de fora para não falar em nome do dono).

Perfis: iniciante (busca com erro de digitação, jogo que não existe), avançado (jogo instalado, compatibilidade),
web (bibliotecas e plataformas), android/deck (mesmas rotas do Play + capas), telegram (sessão viva),
regressão (o que já quebrou uma vez: Devil Kings, capa quebrada, ficha inventada).

Rodada: python3 -m dc.qa_jornadas  (o bot roda sozinho a cada 2 h sem jogo aberto).
Resultado: state/qa-jornadas.json (última rodada) + qa-jornadas.jsonl (histórico); falha nova vira Aviso.
Fluxo: DETECTAR (aqui) -> REPRODUZIR (o passo e a resposta ficam gravados) -> REGISTRAR (Avisos + histórico)
-> CORRIGIR (Claude/IAs) -> TESTAR DE NOVO (próxima rodada confirma que voltou a passar).
"""
from __future__ import annotations

import json
import time
import urllib.parse
from pathlib import Path

from . import api


def _play(paths, rota: str, q: dict | None = None):
    url = rota + ("?" + urllib.parse.urlencode(q) if q else "")
    return api.rotear(paths, "GET", url, None, "deck")


def _jornadas(paths):
    out = []

    def j(perfil, nome, modulos=()):
        def deco(f):
            f.modulos = list(modulos)  # onde a correção provavelmente está (vai para o planejador da Empresa Virtual)
            out.append((perfil, nome, f))
            return f
        return deco

    @j("iniciante", "busca com erro de digitação acha o jogo certo", ["dc/vitrine.py", "dc/play.py"])
    def _():
        cod, r = _play(paths, "/v1/play/buscar", {"q": "Devi king"})
        assert cod == 200, cod
        nomes = [(i["titulo"], i.get("console")) for i in r["itens"]]
        assert ("Devil Kings", "ps2") in nomes, f"esperava Devil Kings PS2, veio {nomes[:4]}"
        assert "sugestao" not in r, "voltou o botão 'Procurar fora da biblioteca'"

    @j("iniciante", "jogo inexistente diz que não achou (sem ficha inventada)", ["dc/play.py", "dc/vitrine.py"])
    def _():
        cod, r = _play(paths, "/v1/play/buscar", {"q": "zzqx kwyjb"})
        assert cod == 200 and r.get("nao_encontrado") is True, r
        assert not any("zzqx" in i["titulo"].lower() for i in r["itens"]), "criou cartão com o texto digitado"

    @j("avancado", "página de jogo conhecido mostra onde roda e destinos liberados", ["dc/play.py"])
    def _():
        cod, r = _play(paths, "/v1/play/jogo", {"ref": "busca:Devil Kings", "titulo": "Devil Kings", "console": "ps2"})
        assert cod == 200, cod
        assert "Não roda" not in (r.get("roda") or {}).get("rotulo", ""), r.get("roda")
        pode = [d["id"] for d in r.get("destinos") or [] if d.get("estado") == "pode"]
        assert pode, f"nenhum destino liberado: {r.get('destinos')}"
        assert r.get("sobre"), "sem sinopse"

    @j("android", "capa do jogo carrega como imagem", ["dc/play.py", "dc/vitrine.py"])
    def _():
        import urllib.request  # pelo servidor HTTP de verdade, como o app pede (a imagem não passa pelo roteador JSON)
        rq = urllib.request.Request("http://127.0.0.1:8766/v1/play/imagem?" + urllib.parse.urlencode(
            {"titulo": "Devil Kings", "tipo": "capa"}), headers={"X-DC-Local": "1"})
        with urllib.request.urlopen(rq, timeout=40) as resp:
            assert resp.status == 200 and resp.headers.get_content_type().startswith("image/"), resp.headers.get_content_type()
            assert len(resp.read()) > 2000, "imagem vazia"

    @j("avancado", "jogo instalado aparece na busca como seu", ["dc/play.py", "dc/universal.py"])
    def _():
        from . import universal as U
        lib = [x for x in U.biblioteca(paths) if len(x.get("titulo") or "") >= 4]
        if not lib:
            return "biblioteca vazia: jornada não se aplica"
        alvo = lib[0]["titulo"]
        cod, r = _play(paths, "/v1/play/buscar", {"q": alvo})
        assert cod == 200 and any(str(i.get("ref", "")).startswith("lib:") for i in r["itens"]), f"'{alvo}' da biblioteca não veio como seu"

    @j("deck", "início do Play monta fileiras", ["dc/play.py"])
    def _():
        cod, r = _play(paths, "/v1/play/home")
        assert cod == 200 and r.get("fileiras"), "início vazio"

    @j("web", "painel de bibliotecas e plataformas responde", ["dc/commander_web.py", "dc/bibliotecas.py", "dc/plataformas.py"])
    def _():
        from . import commander_web as W
        cod, r = W.bibliotecas_web(paths, "GET", "/v1/web/bibliotecas", {}, {})
        assert cod == 200 and r.get("tipos"), "bibliotecas sem tipos"
        cod, r = W.bibliotecas_web(paths, "GET", "/v1/web/plataformas", {}, {})
        assert cod == 200 and len(r.get("plataformas") or []) >= 40, "plataformas faltando"

    @j("telegram", "sessão do Telegram continua válida", ["dc/telegram_fontes.py", "dc/bibliotecas.py"])
    def _():
        from . import bibliotecas as B
        r = B.telegram(paths, "estado", {}, timeout=60)
        if not r.get("configurada"):
            return "Telegram não configurado: jornada não se aplica"
        assert r.get("ok") and r.get("autenticada"), f"sessão caiu: {r.get('erro')}"

    @j("regressao", "bibliotecas do Telegram não baixam arquivo (só descoberta)", ["dc/bibliotecas.py"])
    def _():
        from . import bibliotecas as B
        tg = [b for b in B.listar(paths) if b.get("tipo") == "telegram"]
        if not tg:
            return "nenhuma biblioteca do Telegram: jornada não se aplica"
        assert B.adquirir(paths, {"biblioteca": tg[0]["id"], "titulo": "x"}) == B.MOTIVO_SEM_AQUISICAO

    return out


def rodar(paths, avisar=None) -> dict:
    res = []
    for perfil, nome, f in _jornadas(paths):
        ini = time.time()
        try:
            nota = f()
            res.append({"perfil": perfil, "jornada": nome, "ok": True, "nota": nota, "ms": int((time.time() - ini) * 1000)})
        except AssertionError as e:
            res.append({"perfil": perfil, "jornada": nome, "ok": False, "erro": str(e)[:400], "ms": int((time.time() - ini) * 1000),
                        "modulos": getattr(f, "modulos", [])})
        except Exception as e:  # noqa: BLE001 — falha da jornada é resultado, não derruba as outras
            res.append({"perfil": perfil, "jornada": nome, "ok": False, "erro": f"{type(e).__name__}: {e}"[:400],
                        "ms": int((time.time() - ini) * 1000), "modulos": getattr(f, "modulos", [])})
    st = Path(paths.state)
    antes = {}
    try:
        antes = {r["jornada"]: r["ok"] for r in json.loads((st / "qa-jornadas.json").read_text("utf-8"))["jornadas"]}
    except (OSError, ValueError, KeyError):
        pass
    rel = {"em": time.time(), "ok": sum(r["ok"] for r in res), "falhas": sum(not r["ok"] for r in res), "jornadas": res}
    (st / "qa-jornadas.json").write_text(json.dumps(rel, ensure_ascii=False, indent=1), "utf-8")
    with (st / "qa-jornadas.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rel, ensure_ascii=False) + "\n")
    novas = [r for r in res if not r["ok"] and antes.get(r["jornada"], True)]
    voltou = [r for r in res if r["ok"] and antes.get(r["jornada"]) is False]
    for r in novas:
        txt = f"🧪 QA ({r['perfil']}): falhou «{r['jornada']}» — {r['erro']}"
        with (st / "fabrica_avisos.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": time.time(), "tipo": "qa", "texto": txt, "urgente": True}, ensure_ascii=False) + "\n")
        if avisar:
            avisar(txt)
    for r in voltou:
        if avisar:
            avisar(f"✅ QA: «{r['jornada']}» voltou a passar.")
    return rel


def main() -> int:
    from .paths import get_paths
    rel = rodar(get_paths().ensure())
    for r in rel["jornadas"]:
        print(("OK  " if r["ok"] else "FALHA ") + f"[{r['perfil']}] {r['jornada']}" + (f" — {r.get('erro') or r.get('nota')}" if (r.get("erro") or r.get("nota")) else ""))
    return 0 if not rel["falhas"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
