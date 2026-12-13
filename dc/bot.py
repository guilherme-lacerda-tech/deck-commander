"""M4 — Bot do Telegram (long-polling com urllib; sem dependências).

Segurança (M4.3): token em secrets/telegram (600), whitelist de user_id obrigatória — o primeiro
acesso exige o código de pareamento gerado no Deck (`dc telegram pair`), rate limit por usuário,
log em bot.log sem o token. Aprovação (M12.2) por /aprovar <id> com validade de 1h.
"""
from __future__ import annotations

import json
import re
import secrets as pysecrets
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from . import fila, health, ops, quarantine, syncer
from .paths import Paths, get_paths
from .qbt import Qbt, QbtError
from .store import ApprovalError, Store

RATE = (20, 60)  # 20 comandos por 60 s
STALLED_AFTER = 30 * 60  # sem fontes por 30 min => avisa (uma vez)
PENDING_TTL = 600  # "Switch 1" vale para o próximo arquivo nos próximos 10 min

# Texto livre -> console. "switch 2" é reconhecido para responder que não é suportado.
ALIASES = [
    (r"doom\s*pc", "doom"),
    (r"3ds|n3ds|nintendo\s*3ds|new\s*3ds", "n3ds"),
    (r"wii\s*u|wiiu", "wiiu"),
    (r"ps\s*4|playstation\s*4|play\s*4", "ps4"),
    (r"ps\s*3|playstation\s*3|play\s*3", "ps3"),
    (r"xbox\s*360|x\s*360|\b360\b", "x360"),
    (r"xbox(?!\s*(?:one|series|s\b|x\b))(\s*cl[aá]ssico|\s*original)?", "xbox"),
    (r"dreamcast|\bdc\b", "dc"),
    (r"sega\s*cd|mega\s*cd|segacd", "segacd"),
    (r"saturn|sega\s*saturn", "saturn"),
    (r"master\s*system|\bsms\b", "sms"),
    (r"game\s*gear|\bgg\b", "gg"),
    (r"mega\s*drive|megadrive|genesis|\bmd\b", "genesis"),
    (r"pc\s*engine|turbo\s*grafx|\bpce\b", "pce"),
    (r"arcade|fbneo|neo\s*geo|mame|cps\s*[123]", "arcade"),
    (r"switch\s*2|nsw\s*2|sw2", "switch2"),
    (r"switch(\s*1)?|nsw|nintendo switch", "switch"),
    (r"ps\s*2|playstation\s*2|play\s*2", "ps2"),
    (r"ps\s*1|psx|ps\s*one|playstation(?!\s*[2-9])(\s*1)?|play\s*1", "psx"),
    (r"psp", "psp"), (r"game\s*cube|gamecube|ngc|\bgc\b", "gc"), (r"wii", "wii"),
    (r"n64|nintendo\s*64", "n64"), (r"snes|super\s*nintendo|super\s*nes", "snes"),
    (r"gba|game\s*boy\s*advance", "gba"),
    (r"nds|nintendo\s*ds|ds|dsi", "nds"),
    (r"game\s*boy\s*colou?r|gbc", "gbc"),
    (r"game\s*boy|\bgb\b", "gb"),
    (r"\bnes\b|nintendinho|famicom|nintendo\s*8", "nes"),
]


CURTO = {"psx": "PS1", "ps2": "PS2", "ps3": "PS3", "ps4": "PS4", "psp": "PSP", "switch": "Switch", "nds": "DS", "n3ds": "3DS",
         "gc": "GameCube", "wii": "Wii", "wiiu": "Wii U", "x360": "Xbox 360", "xbox": "Xbox"}


def busca_normal(texto: str) -> str:
    from .busca import normalizar
    return normalizar(texto)


def rotulo(c: str | None) -> str:
    from .emulators import CONSOLES
    return CURTO.get(c or "", (CONSOLES.get(c or "") or {}).get("label", c or "?"))


def parse_console(text: str):
    import re
    t = (text or "").strip().lower()
    for rx, c in ALIASES:
        if re.fullmatch(rf"\s*(?:{rx})\s*", t) or re.search(rf"(?:^|\W)(?:{rx})(?:$|\W)", t):
            return c
    return None
MAGNET_RX = re.compile(r"magnet:\?\S+", re.IGNORECASE)


def valid_magnet(m: str) -> bool:
    """Magnet de verdade: tem o código do torrent (xt=urn:btih:… ou btmh). O qBittorrent confere o resto."""
    return bool(re.search(r"(?i)xt=urn:bt(?:ih|mh):[0-9a-z]+", m or ""))


def looks_like_torrent(data: bytes) -> bool:
    """Arquivo .torrent é um dicionário bencode (começa com 'd' e 'N:chave'); página HTML/zip renomeado não é."""
    return bool(data) and data[:1] == b"d" and b":" in data[:64]


BAD_MAGNET = ("Esse magnet está incompleto ou inválido (falta o código do torrent, \"xt=urn:btih:…\"). "
              "Copie o link inteiro de novo ou encaminhe o arquivo .torrent.")
UNKNOWN_CONSOLE = ("Uso: Switch, 3DS, DS, Wii U, Wii, GameCube, N64, SNES, NES, GBA, Game Boy, PS1, PS2, PS3, PS4, PSP, "
                   "Xbox, Xbox 360, Dreamcast, Saturn, Mega Drive, Master System, Game Gear, Sega CD, PC Engine, Arcade")
# comando citado numa mensagem (só palavras simples: ids de jogo, códigos de tarefa, opções)
COMMAND_IN_TEXT = re.compile(
    r"(/(?:traduzir|converter|sync|devolver|remover|qualidade|controles|status|disk|calibrar)"
    r"(?: (?!<)[A-Za-z0-9_\-]+)*?)(?=[ 	]*(?:$|[—(.,:;→]| - ))", re.MULTILINE)
HELP = """Deck Commander — comandos
Mande só o nome de um jogo (ex.: god). Eu procuro em todas as plataformas e fontes configuradas
e mostro a lista; toque num jogo para ver os detalhes e baixar. Para uma plataforma só: god psp.
Aviso aqui quando o download terminar.

/add [console] <magnet> — baixa (console: ps2 psx gc wii snes n64 gba psp nds switch)
/busca <jogo> [plataforma] — procura em todas as plataformas (o mesmo que mandar só o nome)
/ports — ports nativos (jogos recompilados para PC): versões, Linux, se você tem o jogo · /port <id>
/portatualizar <id> — atualiza agora um port instalado (os instalados também atualizam sozinhos, na tomada)
/melhores <plataforma e/ou gênero> — os mais bem avaliados (ex.: ps2 · fps · rpg psp); também vale mandar só "ps2" ou "fps"
/sync — leva downloads concluídos para a biblioteca  (/sync tudo confirma pacotes grandes)
/console <id ou nome> <console> — diz ou corrige o console de um download (também baixando)
/reiniciar — reinicia o Steam para mostrar jogos novos
/duplicados — jogos repetidos · /remover <nº ou nome> — tira um jogo (pede confirmação)
/qualidade <jogo> nativo|2x|3x|padrão — resolução só daquele jogo · /qualidade lista
/controles — situação dos controles em cada emulador
/baixar — baixa mesmo assim um download que parecia repetido
/devolver <nome> — traz de volta um jogo que você tirou pelo Steam
/bateria sim|nao — baixar também fora da tomada (padrão: só na tomada)
/pc listar | sincronizar | acordar | status — jogos do PC no Deck (aba "Computador")
/musica [playlist | pausar | proxima | anterior | conectar] — Spotify no Deck (conectar: toca sem abrir o app) · cole o link de uma playlist para guardar
/familia — Deck do irmão: status, jogos, puxar <jogo> (magnet + tradução pronta), par, chave, autorizar
/corrigir — mande a foto de uma frase traduzida estranha com /corrigir <jogo> na legenda
/saves <jogo> [deck|pc] — deixa os saves iguais no Deck e no PC (o mais novo vale; conflito você escolhe) · /saves auto sim|nao
/saves continuo — saves iguais entre Deck e RG505 (PSP, PS1, PS2): comece num, termine no outro · /saves usar <save> deck|rg505
/saves rg505 — cópias dos saves do RG505 (com histórico e na nuvem)
/saves copias <jogo> — cópias de save (até 8 semanas) · /saves voltar <jogo> <nº> · /saves proteger <jogo> <nº> (nunca apaga)
/transferir <jogo> — leva o jogo com tudo (emulador, config, saves) para o PC
/trazer — jogos do PC · /trazer <jogo> — traz do PC para o Deck (instala o emulador se faltar)
/traduzir <jogo> — tradução pt-BR com IA (Switch e Pokémon GBA) · /traduzir lista | status | config
/traduzir biblioteca — traduz todos os jogos que ainda não estão em português (pergunta antes)
/converter <jogo> [organizar|descompactar] — Switch: update/DLC e NSZ
/dispositivos — seus aparelhos: ligado/desligado, espaço, bateria, quantos jogos (ou pergunte "quais aparelhos estão ligados?")
/meusjogos [filtro] — todos os jogos de todos os aparelhos (filtros: psp, rg505, deck, zerados, pendentes, favoritos, pt, duplicados, nome)
/zerados · /pendentes · /jogando · /favoritos · /traduzidos — atalhos da lista acima
/marcar <jogo> = zerado|jogando|pausado|quero|abandonado|favorito|arquivado — ou só escreva "zerei Okami"
/pedir <jogo> — (convidado) pede um jogo ao dono, que decide se baixa
/papel — quem usa o bot e o perfil de cada um (dono / convidado) · /papel <número> convidado
/parear <aparelho> — código para ligar o app do celular · /revogar <aparelho> — corta o acesso dele
/trazer_rg505 [jogo] — jogos que só estão no RG505; com o nome, copia para o Deck (ou: "traz Suikoden do RG505")
/instalar <jogo> = rg505 — manda um jogo do Deck para o RG505 (ou: "instala Okami no RG505"); o PC copia quando o RG505 estiver ligado
/oquejogar — sugestão do que jogar agora · /surpresa [filtro] — sorteia um jogo seu (ex.: /surpresa psp pt)
/saude — todos os aparelhos: o que está bem e o que precisa de atenção (avisos chegam sozinhos, sem repetir)
/status · /queue · /disk · /diagnostico [rg505]
/native — resumo somente-leitura dos ports nativos e bloqueios
/retro [2x|3x|4x] — botões de trás: L4 salva, R4 carrega, L5 abre histórico no PS2/volta no tempo nos compatíveis, R5 turbo · /retro desfazer
/nuvem [agora] — saves no Google Drive (ligar pelo PC: tools/pc/nuvem-google.ps1)
/texturas <jogo> <link> — texturas HD (PS2, GameCube, Wii)
/netplay <jogo> — jogar em rede com o Deck do par (RetroArch) · /netplay aceitar
/conquistas — seu progresso no RetroAchievements · /conquistas configurar <usuário> <chave>
/capas — liga as capas dos jogos (chave grátis do SteamGridDB) · /configurar — o que falta configurar
/pkg — PS3/PS4: estado do processamento, /pkg tentar, /pkg auditar, /pkg reverter
/fabrica — IAs, integração contínua, ports entregues e Commander Remaster
/vault — registra seus dumps autorizados, valida e encaminha ao Commander Port
/atualizar — confere se há versão nova do Deck Commander e atualiza
/voltar — desfaz a última atualização do Deck Commander (se algo parou de funcionar)
/verificar <jogo> — confere se o arquivo é a cópia original (listas No-Intro/Redump) · /dats baixar <console>
/cheats <jogo> — cheats do jogo (retrô) com nome em português · /cheats <jogo> ligar 1 3 · /cheats <jogo> nenhum
/comparar <jogo> — versões do jogo por plataforma: nota de cada versão e onde roda bem (com a origem da informação)
/portsnovos — projetos de port populares que ainda não estão no catálogo (radar diário, não verificados)
/multiplayer [jogo] — jogos que você e seu irmão podem jogar em rede; com o nome, confere tudo antes de convidar
/desempenho <jogo> — o que aprendi do jogo: qualidade, consumo, FPS das últimas partidas e se o emulador novo piorou
/emuladores — versão de cada emulador, atualização esperando, fixados · /emulador fixar|liberar|voltar <nome>
/franquia <nome> — jogos da série em ordem de lançamento, com o que você tem e zerou
/parecidos <jogo> [plataforma] — jogos parecidos (gênero, franquia, estúdio) · ou escreva "jogo parecido com DMC3"
/viagem <dias> [jogos] — prepara o Deck para viajar (espaço, backup, saves, jogos sem internet) e pausa atualizações · /viagem fim
/desejo <jogo> — lista de desejos: confiro 1x por dia e aviso quando aparecer fonte ou PT-BR · /desejos mostra · /desejo tirar <nome>
/resumo [dias] — o que você jogou, baixou e zerou (semana por padrão); chega sozinho domingo 20h · /resumo semanal nao
/silencioso — o que muda quando você joga (downloads limitados, tradução em prioridade baixa) · sim|nao · limite <MB/s>
/fila — downloads em ordem (ou pergunte "o que está baixando?") · /prioriza <nome> — passa para o primeiro lugar
/pausar <nome> · /retomar <nome> · /cancelar <nome> — um download só (cancelar não apaga o que já baixou)
/pause · /resume — todos os downloads
/quarantine list | review <id> | clear <id>
/aprovar <id> — aprova operação pendente (vale 1h)
/sos — safe-mode (desliga automações, não apaga nada) · /sos off"""


# Perfis (2.0 §33): "dono" pode tudo; "convidado" só olha, busca e marca (lista do que PODE: comando novo nasce
# bloqueado para convidado). O primeiro pareado é sempre dono.
PERMITIDO_CONVIDADO = {"/help", "/start", "/busca", "/procurar", "/bp", "/bi", "/bf", "/melhores", "/top", "/dp",
                       "/meusjogos", "/instalados", "/zerados", "/pendentes", "/jogando", "/favoritos", "/traduzidos",
                       "/oquejogar", "/sugestao", "/surpresa", "/parecidos", "/parecido", "/franquia", "/serie",
                       "/comparar", "/desejo", "/desejos", "/dispositivos", "/aparelhos", "/status", "/queue", "/fila",
                       "/downloads", "/ports", "/port", "/portsnovos", "/resumo", "/diario", "/marcar", "/saude",
                       "/desempenho", "/papel", "/pedir", "/native"}


def _arquivo_status_native() -> Path:
    return Path(__file__).resolve().parents[1] / "docs/native-engine/STATUS.md"


def resumo_native() -> str:
    """Resume o relatório publicado sem regenerá-lo nem alterar o Native Engine."""
    arquivo = _arquivo_status_native()
    try:
        linhas = arquivo.read_text("utf-8").splitlines()
    except OSError:
        return "⚙️ Port nativo\nSTATUS.md ainda não foi gerado."
    selecionadas = []
    for linha in linhas:
        if linha.startswith(("## ", "- Estado:", "- Edição:", "- Bloqueios:", "  - ")):
            selecionadas.append(linha)
    if not selecionadas:
        return "⚙️ Port nativo\nO STATUS.md não contém projetos resumíveis."
    texto = "⚙️ Port nativo\n" + "\n".join(selecionadas)
    return texto[:3500] + ("…" if len(texto) > 3500 else "")


class Bot:
    def __init__(self, paths: Paths, token: str):
        self.paths, self.token = paths, token
        self.api = f"https://api.telegram.org/bot{token}/"
        self.cfg_path = paths.config / "telegram.json"
        self.cfg = json.loads(self.cfg_path.read_text("utf-8")) if self.cfg_path.exists() else {"allowed": []}
        self.store = Store(paths.db)
        self.qbt = Qbt.from_paths(paths)
        self.hits: dict[int, deque] = defaultdict(deque)
        self.search_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="catalog-search")
        self.searches = {}
        self.buscas = {}  # uid -> (texto, chat, future) da busca multiplataforma em andamento
        self.descobertas = {}  # uid -> lista de "mais bem avaliados" sendo montada (dc/descobrir.py)
        self.ports_pedidos = {}  # uid -> consulta de versões dos ports nativos (dc/ports_nativos.py)
        import threading
        self.trava = threading.RLock()  # laço do Telegram x thread de manutenção (ambos mexem em self.cfg)

    # -- infra -----------------------------------------------------------------
    def log(self, msg: str) -> None:
        self.paths.logs.mkdir(parents=True, exist_ok=True)
        with open(self.paths.logs / "bot.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now(timezone.utc).isoformat()} {msg.replace(self.token, '***')}\n")

    def call(self, method: str, **params):
        data = urllib.parse.urlencode(params).encode()
        with urllib.request.urlopen(self.api + method, data=data, timeout=70) as r:
            return json.loads(r.read())["result"]

    def _button(self, label: str, command: str) -> dict:
        """Botão que, ao tocar, executa `command` como se você tivesse digitado (guardado por um código curto,
        porque o Telegram só aceita 64 bytes no botão)."""
        import hashlib
        key = hashlib.sha1(command.encode()).hexdigest()[:12]
        bt = self.cfg.setdefault("botoes", {})
        bt[key] = command
        while len(bt) > 200:
            bt.pop(next(iter(bt)))
        return {"text": label[:60], "callback_data": "c:" + key}

    def send(self, chat: int, text: str, buttons: list | None = None) -> None:
        """`buttons`: lista de textos (o botão envia o próprio texto, ex.: "Sim") ou (rótulo, comando); uma LISTA de
        (rótulo, comando) vira uma linha com vários botões lado a lado (ex.: "ℹ️ jogo" e "⬇️").
        Todo comando citado na mensagem (ex.: "/traduzir aprovar 1a2b") também vira botão."""
        with self.trava:  # chamado pelo laço do Telegram e pela thread de manutenção (mexe em self.cfg)
            self._send(chat, text, buttons)

    def _send(self, chat: int, text: str, buttons: list | None = None) -> None:
        text = text.replace(self.token, "***")
        linhas: list[list[tuple[str, str]]] = []
        for b in list(buttons or []) + (self.__dict__.pop("next_buttons", None) or []):  # + pedidos pelo comando
            if isinstance(b, list):
                linhas.append([tuple(x) for x in b])
            else:
                linhas.append([(b, b) if isinstance(b, str) else tuple(b)])
        found = [m for m in COMMAND_IN_TEXT.finditer(text)
                 if " " in m.group(1) and not text[m.end():m.end() + 2] == " <"]  # só comando completo
        if len(found) <= 6:  # mensagem de ajuda (cheia de comandos) não vira painel de botões
            for m in found:
                c = m.group(1).strip()
                if c not in [x[1] for linha in linhas for x in linha]:
                    linhas.append([(c, c)])
        btns = [x for linha in linhas for x in linha]
        yn = {lbl.lower(): cmd for lbl, cmd in btns if lbl.lower() in ("sim", "não")}
        if len(yn) == 2:  # pergunta Sim/Não: "sim"/"não" digitado vale como tocar no botão (por 1 hora)
            self.cfg["sim_nao"] = {"chat": chat, "sim": yn["sim"], "nao": yn["não"], "at": time.time()}
        chunks = [text[i:i + 3900] for i in range(0, len(text), 3900)] or [""]
        for n, chunk in enumerate(chunks):
            extra = {}
            if btns and n == len(chunks) - 1:
                if len(btns) <= 2 and all(len(linha) == 1 for linha in linhas) and not any(len(lbl) > 12 for lbl, _ in btns):
                    rows = [[self._button(lbl, cmd) for lbl, cmd in btns]]  # Sim / Não lado a lado
                else:
                    rows = [[self._button(lbl, cmd) for lbl, cmd in linha] for linha in linhas]
                extra["reply_markup"] = json.dumps({"inline_keyboard": rows})
                self.save_cfg()
            elif not btns:
                # tira teclado de resposta que ficou preso de versão antiga ("Sim / Não" fixo no rodapé do
                # Telegram, visto pelo dono em 28/11/2026); o bot de hoje só usa botões dentro da mensagem
                extra["reply_markup"] = json.dumps({"remove_keyboard": True})
            self.call("sendMessage", chat_id=chat, text=chunk, **extra)

    def handle_callback(self, cq: dict) -> None:
        """Toque num botão: roda o comando guardado como se a pessoa tivesse digitado."""
        try:
            self.call("answerCallbackQuery", callback_query_id=cq["id"])
        except Exception:  # noqa: BLE001
            pass
        data = cq.get("data") or ""
        command = self.cfg.get("botoes", {}).get(data[2:]) if data.startswith("c:") else None
        chat = (cq.get("message") or {}).get("chat", {}).get("id")
        if chat is None:
            return
        if not command:  # botão de uma mensagem antiga (o código já saiu da memória do bot)
            self.send(chat, "Esse botão é de uma mensagem antiga e não vale mais. Mande o comando de novo "
                            "(ou /help).")
            return
        uid = cq["from"]["id"]
        self.log(f"{uid}: botão {command}")
        try:
            reply = self.handle_message({"from": {"id": uid}, "chat": {"id": chat}, "text": command})
        except Exception as e:  # noqa: BLE001 — o botão nunca fica sem resposta
            self.log(f"erro no botão {command}: {e!r}")
            reply = f"❌ Deu erro ao rodar {command.split()[0]}: {e}. Nada foi apagado; tente de novo ou mande /diagnostico."
        if reply:
            self.send(chat, reply)

    def save_cfg(self) -> None:
        with self.trava:
            self._save_cfg()

    def _save_cfg(self) -> None:
        tmp = self.cfg_path.with_name("telegram.json.tmp")
        tmp.write_text(json.dumps(self.cfg, indent=1), "utf-8")
        tmp.replace(self.cfg_path)

    def limited(self, uid: int) -> bool:
        q, now = self.hits[uid], time.monotonic()
        while q and now - q[0] > RATE[1]:
            q.popleft()
        q.append(now)
        return len(q) > RATE[0]

    # -- comandos --------------------------------------------------------------
    def handle(self, uid: int, chat: int, text: str) -> str:
        parts = (text or "").strip().split()
        if not parts:
            return ""
        cmd, args = parts[0].split("@")[0].lower(), parts[1:]
        op = self.cfg.get("pergunta_op")
        if op and uid in self.cfg["allowed"] and text.strip().lower() in ("sim", "s", "não", "nao", "n"):
            from .traducao import run as trad_run
            self.cfg.pop("pergunta_op", None); self.save_cfg()
            yes = text.strip().lower() in ("sim", "s")
            if (trad_run.load_job(self.paths, op) or {}).get("status") == "aguardando ok":  # pergunta de motor
                return trad_run.answer_motor(self.paths, op, yes)
            return trad_run.answer_generic(self.paths, op, yes)
        if uid not in self.cfg["allowed"]:
            code = pairing_code_valid(self.paths)
            if cmd == "/start" and code and args and not pysecrets.compare_digest(args[0].encode(), code.encode()):
                pairing_failed(self.paths)
                self.log(f"código de pareamento errado de {uid}")
            if cmd == "/start" and code and args and pysecrets.compare_digest(args[0].encode(), code.encode()):
                self.cfg["allowed"].append(uid); self.save_cfg()
                (self.paths.state / "telegram-pairing").unlink()
                self.log(f"usuário {uid} pareado")
                return "Pareado ✅\n\n" + HELP
            self.log(f"recusado usuário {uid}: {cmd}")
            if cmd == "/start" and args:
                return ("Acesso negado: código errado ou vencido (vale 30 min). Gere outro no Deck: "
                        "python3 -m dc x telegram-pair — e mande /start <código>.")
            return "Acesso negado. Pareie com /start <código> (o código é gerado no Deck)."
        if self.limited(uid):
            return "Calma 🙂 muitos comandos por minuto."
        self.log(f"{uid}: {cmd} {' '.join(a if not a.startswith('magnet:') else 'magnet:…' for a in args)}")
        if self.papel(uid) == "convidado" and cmd not in PERMITIDO_CONVIDADO:
            return "Seu perfil é convidado: dá para buscar, ver e marcar jogos. Baixar, remover e configurar ficam com o dono."
        if cmd == "/papel":
            return self._comando_papel(uid, args)
        if cmd == "/pedir":  # convidado pede um jogo; o dono decide (controle familiar, 2.0 §33)
            jogo = " ".join(args).strip()
            if not jogo:
                return "Uso: /pedir <nome do jogo>"
            dono = (self.cfg.get("allowed") or [None])[0]
            if dono is None:
                return "Ainda não há dono configurado."
            self.send(dono, f"Pedido de jogo do usuário {uid}: {jogo}", buttons=[f"/busca {jogo[:50]}"])
            return f"Pedido enviado ao dono: {jogo}. Ele decide se baixa."
        P, S = self.paths, self.store
        if cmd in ("/help", "/start"):
            return HELP
        if cmd in ("/procurar", "/busca"):
            titulo = " ".join(args).strip()
            return self._iniciar_busca(uid, titulo, chat) if titulo else "Uso: /busca <nome do jogo> [plataforma]"
        if cmd in ("/bt", "/bm", "/bc"):
            return self._comando_destinos(uid, chat, cmd, args)
        if cmd in ("/bp", "/bf", "/bi", "/bd"):
            return self._comando_busca(uid, chat, cmd, args)
        r = self._universal(cmd, args, uid)
        if r is not None:
            return r
        if cmd in ("/melhores", "/top"):
            from . import descobrir
            pedido_desc = descobrir.interpretar(" ".join(args)) if args else None
            if not pedido_desc:
                return "Uso: /melhores <plataforma e/ou gênero> — ex.: /melhores ps2 · /melhores fps · /melhores rpg psp"
            return self._iniciar_descoberta(uid, chat, pedido_desc)
        if cmd == "/dp":  # página da lista de melhores
            return self._pagina_descoberta(uid, args)
        if cmd in ("/acervo", "/distribuir", "/distribuirarq"):  # acervo autorizado (dc.telegram_distribuidor)
            from . import telegram_distribuidor as TD
            return TD.comando(self, chat, cmd, args)
        if cmd == "/ports":
            return self._iniciar_ports(uid, chat)
        if cmd == "/port":
            return self._detalhe_port(args[0] if args else "")
        if cmd == "/portatualizar":
            return self._atualizar_port(args[0] if args else "")
        if cmd == "/avisar":
            texto = " ".join(args).strip()[:120]
            if not texto:
                return "Uso: /avisar <jogo> [plataforma]"
            self.cfg.setdefault("vigias", {})[f"{uid}:{texto.casefold()}"] = {
                "uid": uid, "texto": texto, "chat": chat, "at": time.time(), "proxima": time.time() + 6 * 3600}
            self.save_cfg()
            return f"🔔 Guardei «{texto}». Pesquiso de novo a cada 6 horas (por 30 dias) e aviso aqui quando aparecer."
        if cmd == "/buscar_novamente":
            pedido = self.cfg.get("catalogo", {}).get(str(uid)) or {}
            if not pedido.get("console"):
                return "Mande o nome do jogo para iniciar um pedido."
            return self.handle_message({"from": {"id": uid}, "chat": {"id": chat},
                                        "text": rotulo(pedido["console"])})
        if cmd == "/resultado":
            pedido = self.cfg.get("resultados_busca", {}).get(str(uid)) or {}
            try:
                n = int(args[0]) - 1
                itens = pedido["itens"]
                if time.time() - pedido["at"] >= PENDING_TTL or n < 0 or n >= len(itens):
                    raise ValueError()
                item = itens[n]
            except (IndexError, KeyError, TypeError, ValueError):
                return "Resultado inválido ou vencido. Procure o jogo novamente."
            if item.get("magnet"):
                resposta = self.handle(uid, chat, f"/add {pedido['console']} {item['magnet']}")
            else:
                if ops.in_safe_mode(P):
                    return "Safe-mode ativo; nenhum download foi iniciado."
                from . import dedup, prowlarr
                try:
                    dados = prowlarr.baixar_torrent(P, item.get("download_url", ""))
                    if not looks_like_torrent(dados):
                        return "O arquivo recebido não é um torrent válido."
                    nome = dedup.torrent_name(dados) or item["titulo"]
                    if self._already(nome, pedido["console"]):
                        return "Esse jogo já parece estar na biblioteca ou na fila; não baixei outra cópia."
                    self.qbt.add_file(dados, "resultado.torrent", pedido["console"],
                                      str(Path(syncer._cfg(P)["downloads_root"]) / pedido["console"]))
                except (prowlarr.BuscaErro, QbtError):
                    return "Não consegui adicionar o torrent. Verifique a fonte e o qBittorrent."
                resposta = "Adicionado (" + pedido["console"] + "). Aviso quando terminar." + self._power_note()
            if resposta.startswith("Adicionado"):
                self.cfg["resultados_busca"].pop(str(uid), None)
                self.save_cfg()
            return resposta
        if cmd == "/add":
            if not args:
                return "Uso: /add [console] <magnet>"
            if ops.in_safe_mode(P):
                return "Safe-mode ativo."
            mg = next((a for a in args if a.lower().startswith("magnet:")), None)
            if not mg:
                return BAD_MAGNET if any("magnet" in a.lower() for a in args) else                     "Link inválido: o /add precisa de um magnet (começa com magnet:?xt=…). Uso: /add [console] <magnet>"
            if not valid_magnet(mg):
                return BAD_MAGNET
            rest = " ".join(a for a in args if a is not mg)
            console = parse_console(rest) if rest else None
            if rest and not console:
                return f"Não conheço o console \"{rest[:30]}\". Não baixei.\n{UNKNOWN_CONSOLE}"
            if console == "switch2":
                return "Switch 2 ainda não é suportado no Deck (o Lichii é experimental). Não baixei."
            magnet = mg
            if ops.in_safe_mode(P):
                return "Safe-mode ativo."
            going = self._downloading(magnet)
            if going:
                return f"Esse download já está na fila ({going}). Aviso quando terminar."
            cat = console or "auto"
            from . import dedup
            dup = self._already(dedup.magnet_name(magnet), console)
            if dup:
                self.cfg["held"] = {"magnet": magnet, "cat": cat, "name": dedup.magnet_name(magnet), "at": time.time()}
                self.save_cfg()
                return f"⚠️ Parece repetido: {dup}.\nNão baixei. Se quer mesmo assim (outra versão/idioma), mande /baixar"
            try:
                self.qbt.add(magnet, cat, str(Path(syncer._cfg(P)["downloads_root"]) / cat))
            except QbtError as e:
                return f"❌ {e} (sem internet? o /sync continua funcionando com o que já baixou)"
            h = dedup.magnet_hash(magnet)
            if console:
                self.cfg.get("sem_console", {}).pop(str(uid), None); self.save_cfg()
                fim = f"\nConsole errado? /console {h[:8]} <console>" if h else ""
                return f"Adicionado ({cat}). Aviso quando terminar." + fim + self._power_note()
            self._lembrar_sem_console(uid, h, dedup.magnet_name(magnet) or "o download"); self.save_cfg()
            return ("Adicionado (descubro o console quando terminar). Se você souber, responda só o nome do console "
                    "(ex.: PS1).") + self._power_note()
        if cmd == "/sync":
            return syncer.run_sync(P, S, self.qbt, confirm_many=bool(args and args[0] == "tudo"),
                                   explicit=self.cfg.get("explicit"))
        if cmd in ("/console", "/aprovar") and not args:
            return "Uso: /console <id> <console>" if cmd == "/console" else "Uso: /aprovar <id>"
        if cmd == "/console" and len(args) == 2:
            st = syncer._state(P)
            alvo = args[0].lower()
            h = next((k for k in st.get("pending", {}) if k.startswith(alvo)), None)
            nome = st.get("pending", {}).get(h) if h else None
            if not h:  # ainda baixando (ex.: console errado escolhido na hora de mandar — Deck 14/11/2026)
                try:
                    ts = self.qbt.torrents()
                except Exception:  # noqa: BLE001 — qBittorrent fora do ar
                    ts = []
                t = next((t for t in ts if (t.get("hash") or "").startswith(alvo)), None) or next(
                    (t for t in ts if len(alvo) >= 3 and alvo in (t.get("name") or "").lower()), None)
                if t:
                    h, nome = t["hash"], t.get("name") or t["hash"][:8]
            if not h:
                return "Não achei esse download (nem baixando, nem esperando o console)."
            console = parse_console(args[1])
            if not console:
                return f"Não conheço o console \"{args[1][:30]}\".\n{UNKNOWN_CONSOLE}"
            ing = st.get("ingested", {}).get(h, {})
            if ing and not ing.get("skipped"):
                return f"{nome} já foi para a biblioteca; o console dele não muda mais por aqui."
            self._definir_console(h, console); self.save_cfg()
            return f"Ok, {nome} = {rotulo(console)}." + (" Rode /sync." if h in st.get("pending", {}) else
                                                         " Vale quando terminar de baixar.")
        if cmd == "/transferir":  # leva um jogo + emulador + config + saves do Deck para o PC
            from .transferir import comando_transferir
            return comando_transferir(self, args)
        if cmd == "/trazer":  # traz um jogo do PC (jogo + dados do emulador) para o Deck
            from .receber import comando_trazer
            return comando_trazer(self, args)
        if cmd == "/playlist":  # /playlist <nome> <link do Spotify>
            link = next((x for x in args if "open.spotify.com" in x or x.startswith("spotify:")), "")
            if not link:
                return "Uso: /playlist <nome> <link da playlist> (ou só cole o link do Spotify aqui)"
            return self._guardar_playlist(" ".join(x for x in args if x != link), link)
        if cmd == "/corrigir":
            return ("Mande uma FOTO (ou print) da frase estranha com a legenda /corrigir <nome do jogo>. "
                    "Pode dizer o que está errado depois de uma barra: /corrigir Zelda | o certo é Reino Cogumelo")
        if cmd == "/retro":  # botões de trás (salvar/carregar estado, voltar no tempo, turbo) nos emuladores
            from . import retro as RT
            if args[:1] == ["desfazer"]:
                return RT.desfazer()
            turbo = float(args[0].rstrip("x")) if args and args[0].rstrip("x") in ("2", "3", "4") else 2.0
            return RT.aplicar(turbo=turbo)
        if cmd in ("/texturas", "/netplay"):  # 0.8: texturas HD (PS2/GC/Wii) e jogo em rede com o par
            from . import v08_comandos as V
            return V.texturas(self, args) if cmd == "/texturas" else V.netplay(self, args)
        if cmd == "/nuvem":  # saves no Google Drive (ligar: tools/pc/nuvem-google.ps1 no PC)
            from . import nuvem
            n, _ = nuvem.do_deck()
            if not n.configurada():
                return ("☁️ Nuvem ainda não ligada. No PC, rode tools/pc/nuvem-google.ps1: abre o navegador, você entra "
                        "no Google uma vez e o Deck passa a guardar os saves na pasta DeckCommander do seu Drive.")
            if args[:1] == ["agora"]:
                return "\n".join(n.sincronizar()) or "Nenhuma pasta de save ainda."
            return "☁️ Saves na nuvem (de hora em hora):\n" + (n.resumo() or "nada sincronizado ainda") + "\n/nuvem agora"
        if cmd == "/conquistas" and args[:1] == ["configurar"]:
            return self._configurar_conquistas(chat, args[1:])
        if cmd == "/conquistas":  # RetroAchievements: progresso dos jogos recentes (pedido 15/11/2026)
            from . import conquistas
            if not conquistas.credenciais(P):
                return self._configurar_conquistas(chat, [])
            return conquistas.texto(conquistas.resumo(P))
        if cmd in ("/capas", "/capa"):
            return self._configurar_capas(chat, args)
        if cmd == "/configurar":
            return self._checklist_configuracao()
        if cmd == "/atualizar" and args[:1] == ["automatico"]:
            from . import atualizar
            liga = (args[1:2] or ["sim"])[0].lower() in ("sim", "s", "on", "liga", "ligar")
            atualizar.definir_automatica(P, liga)
            return ("🔄 Atualização automática LIGADA: na tomada e sem jogo aberto, o Deck atualiza sozinho (testa antes; "
                    "/voltar desfaz)." if liga else "Atualização automática desligada: só aviso; você atualiza com /atualizar.")
        if cmd == "/atualizar":  # versão nova do GitHub: baixa, testa no Deck e troca (pedido 15/11/2026)
            from . import atualizar
            if args[:1] != ["sim"]:
                nova = atualizar.verificar(P)
                if not nova:
                    if atualizar.estado(P).get("consulta_ok") is False:
                        return "⚠️ Não consegui consultar atualizações agora. Confira a conexão e tente novamente."
                    return "✅ O Deck Commander já está na versão mais nova."
                self.next_buttons = [("Atualizar agora", "/atualizar sim")]
                return (f"🆕 Versão de {nova['data']}: {nova['resumo']}\nAtualizo agora? Jogos, saves e configurações "
                        "ficam como estão; /voltar desfaz.")
            import subprocess
            subprocess.run(["systemd-run", "--user", "--collect", "--unit", "dc-atualizar-bot", "python3", "-m",
                            "dc.atualizar", "aplicar"], cwd=str(Path(__file__).resolve().parents[1]),
                           capture_output=True, check=False)
            return "⏳ Baixando e testando a versão nova (1-2 min). Aviso aqui quando terminar."
        if cmd == "/voltar":  # desfaz a última atualização (troca pela versão anterior guardada)
            from . import versao
            txt, self.next_buttons = versao.comando(args)
            return txt
        if cmd == "/saves":  # sincronizar saves Deck <-> PC de um jogo (o PC busca o pedido em até 5 min)
            return self._saves(args)
        if cmd == "/familia":  # dois Decks pareados: catálogo (magnet + tradução pronta) do par
            from . import familia_servico
            return familia_servico.comando(self, args)
        if cmd == "/musica":  # Spotify no Deck: tocar playlist, pausar, próxima, o que está tocando
            return self._musica(args)
        if cmd == "/pc":  # jogos do PC transmitidos para o Deck (aba "Computador")
            from . import pc_remoto
            return pc_remoto.comando_pc(self, args)
        if cmd == "/bateria":
            return self._battery(args)
        if cmd == "/baixar":
            return self._release_held()
        if cmd == "/duplicados":
            return self._duplicates()
        if cmd == "/devolver":
            return self._bring_back(args)
        if cmd in ("/traduzir", "/converter"):
            from .traducao import comandos as trad
            return (trad.traduzir if cmd == "/traduzir" else trad.converter)(self, args)
        if cmd == "/remover":
            return self._remove(args)
        if cmd == "/qualidade":
            return self._quality(args)
        if cmd == "/repouso":  # modo repouso: na tomada com download/tradução o Deck não dorme até terminar
            from . import repouso
            f = self.paths.config / "repouso-desligado"
            if args[:1] and args[0].lower() in ("nao", "não"):
                f.write_text("1")
            elif args[:1] and args[0].lower() == "sim":
                f.unlink(missing_ok=True)
            if not repouso.permitido():
                return ("🌙 Modo repouso precisa de uma permissão de administrador, UMA vez. No Deck (Konsole), digite com "
                        "a sua senha:\nsudo bash ~/deck-commander/tools/deck/permitir-repouso.sh")
            return ("🌙 Modo repouso: " + ("LIGADO" if repouso.ligado(self.paths) else "DESLIGADO") + ". Ligado, na "
                    "tomada, com download ou tradução andando, o Deck não dorme até terminar.\n/repouso sim|nao")
        if cmd == "/continuar":  # continuar de onde parou: sim | nao | esquecer <jogo>
            from . import continuar
            if args[:1] and args[0].lower() in ("sim", "nao", "não"):
                continuar.definir(self.paths, args[0].lower() == "sim")
            elif args[:1] and args[0].lower() == "esquecer" and args[1:]:
                from .remove import find
                hits = find(self._map(), " ".join(args[1:]))
                if len(hits) != 1:
                    return "Não achei um só jogo com esse nome."
                return ("▶️ Ponto de continuar apagado: o jogo abre do começo na próxima vez." if continuar.esquecer(
                    self.paths, hits[0]) else "Esse jogo não tinha ponto de continuar.")
            return ("▶️ Continuar de onde parou: " + ("LIGADO" if continuar.ligado(self.paths) else "DESLIGADO")
                    + ". Ligado, o jogo abre no ponto salvo (botão Steam, antes de dormir e a cada 10 min).\n"
                    "/continuar sim|nao · /continuar esquecer <jogo> (abrir do começo)")
        if cmd == "/perfil":  # Beleza / Desempenho / Retrô / Automático para todos os jogos
            from . import perfil
            nome = {"beleza": "beleza", "desempenho": "desempenho", "retro": "retro", "retrô": "retro",
                    "auto": "auto", "automatico": "auto", "automático": "auto"}.get((args[:1] or [""])[0].lower())
            if not nome:
                self.next_buttons = [("✨ Beleza", "/perfil beleza"), ("⚡ Desempenho", "/perfil desempenho"),
                                     ("📺 Retrô", "/perfil retro"), ("🤖 Automático", "/perfil auto")]
                return "🎨 Perfil agora: " + perfil.PERFIS[perfil.atual(self.paths)] + "\nEscolha um:"
            perfil.definir(self.paths, nome)
            return f"🎨 Perfil: {perfil.PERFIS[nome]}. Vale na próxima vez que abrir um jogo."
        if cmd == "/controles":
            from . import controls
            return "\n".join(("✅ " if c.ok else "⚠️ ") + f"{c.emulator}: {c.detail}" for c in controls.check()) + \
                "\n(o mapeamento vale para todos os jogos do emulador; ajuste por jogo: Steam → Controle no atalho)"
        if cmd == "/reiniciar":
            if ops.game_running():
                return "Tem jogo aberto — feche antes."
            try:
                return ops.restart_steam()
            except RuntimeError as e:
                return f"❌ {e}"
        if cmd == "/status":
            return health.status_text(P, S, self.qbt)
        if cmd == "/native":
            return resumo_native()
        if cmd in ("/ps4", "/ps3"):  # Commander Port: estado do port, qualidade e jogos (respostas: dc.bot_consoles)
            from . import bot_consoles, consoles_estado
            r = bot_consoles.responder(cmd[1:], list(args), consoles_estado.estado(Path(syncer._cfg(P)["roms_root"])))
            consoles_estado.aplicar(r["acao"])
            return r["texto"]
        if cmd == "/pkg":  # pós-processamento PS3/PS4 (dc.pkg_processor)
            from . import pkg_comandos
            return pkg_comandos.responder(P, Path(syncer._cfg(P)["roms_root"]), list(args))
        if cmd in ("/fabrica", "/ias"):  # acompanhamento da fábrica de ports e das IAs (resumo enviado pelo PC)
            from . import fabrica_status
            return fabrica_status.texto(P.state)
        if cmd == "/vault":
            from . import vault_comandos
            return vault_comandos.responder(P, Path(syncer._cfg(P)["roms_root"]), list(args))
        if cmd in ("/queue", "/fila", "/downloads"):
            try:
                ts = self.qbt.torrents()
            except QbtError as e:
                return str(e)
            return fila.texto(ts)
        if cmd in ("/prioriza", "/prioridade", "/pausar", "/retomar", "/cancelar"):
            return self._mexer_na_fila(cmd, " ".join(args))
        if cmd in ("/pause", "/resume"):
            try:
                hs = [t["hash"] for t in self.qbt.torrents()]
                (self.qbt.pause if cmd == "/pause" else self.qbt.resume)(hs)
            except QbtError as e:
                return str(e)
            return f"{len(hs)} download(s) {'pausado(s)' if cmd == '/pause' else 'retomado(s)'}. (o /sync não é afetado)"
        if cmd == "/disk":
            from . import vdf
            try:
                sc = vdf.read_shortcuts(syncer.shortcuts_path())
            except (OSError, ValueError):  # Steam ainda sem login: lista sem "última vez jogado"
                sc = []
            items = health.disk_report(syncer.rom_roots(), sc)
            return "\n".join(f"{i['size'] / 1e9:5.1f} GB  {Path(i['path']).name[:40]}  (última vez: {i['last_played']})"
                             + ("  ← candidato" if i["suggest_remove"] else "") for i in items) + \
                "\n(sugestão apenas — nada é apagado automaticamente)"
        if cmd == "/saude" or (cmd == "/diagnostico" and args[:1] and args[0].lower() in ("rg505", "todos", "tudo")):
            from . import universal
            try:
                universal.gravar_batimento(P, universal.batimento_deck(P))
            except Exception:  # noqa: BLE001
                pass
            deck = [f"{x.problem}: {x.detail}" for x in health.diagnose(P, S, repair=False) if not x.ok]
            return universal.texto_saude(P, deck_problemas=deck)
        if cmd == "/diagnostico":
            fs = health.diagnose(P, S, repair=True)
            return "\n".join(f"{'✅' if x.ok else ('🔧' if x.mode == 'auto' else '❓' if x.mode == 'ask' else '⚠️')} "
                             f"{x.problem}: {x.detail}" + (f" → {x.action}" if x.action else "") for x in fs)
        if cmd == "/quarantine":
            sub = args[0] if args else "list"
            if sub == "list":
                es = quarantine.list_entries(P.quarantine)
                return "\n".join(f"{e.id}: {e.reason[:60]}" + (" [REVISÃO VENCIDA]" if e.overdue else "") for e in es) or "Quarentena vazia."
            if sub == "review" and len(args) > 1:
                e = next((e for e in quarantine.list_entries(P.quarantine) if e.id == args[1]), None)
                return f"{e.id}\nmotivo: {e.reason}\norigem: {e.original_path}\nrevisar até: {e.review_by[:10]}" if e else "Não achei."
            if sub == "clear" and len(args) > 1:
                quarantine.clear(P.quarantine, args[1]); return "Removido da quarentena."
            return "Uso: /quarantine list | review <id> | clear <id>"
        if cmd == "/aprovar" and args:
            try:
                S.approve(args[0]); return f"Aprovado {args[0]}."
            except ApprovalError as e:
                return f"Recusado: {e}"
        if cmd == "/sos":
            if args and args[0] == "off":
                return "\n".join(ops.safe_mode_off(P)) or "Safe-mode desligado."
            return "Safe-mode ATIVADO.\n" + "\n".join(ops.safe_mode_on(P, f"/sos por {uid}", S))
        return "Comando desconhecido. /help"

    # -- perfis (2.0 §33) ---------------------------------------------------------------------------------------------
    def papel(self, uid: int) -> str:
        allowed = self.cfg.get("allowed") or []
        if allowed and uid == allowed[0]:
            return "dono"
        return self.cfg.get("papeis", {}).get(str(uid), "dono")

    def _comando_papel(self, uid: int, args: list[str]) -> str:
        allowed = self.cfg.get("allowed") or []
        if len(args) == 2 and args[0].lstrip("-").isdigit() and args[1] in ("dono", "convidado"):
            if self.papel(uid) != "dono":
                return "Só o dono muda os perfis."
            alvo = int(args[0])
            if alvo not in allowed:
                return "Esse usuário não está pareado com o bot."
            if allowed and alvo == allowed[0]:
                return "O primeiro pareado é sempre dono."
            self.cfg.setdefault("papeis", {})[str(alvo)] = args[1]
            self.save_cfg()
            return f"Usuário {alvo}: {args[1]}."
        linhas = ["Perfis do bot:"] + [f"• {u} — {self.papel(u)}" + (" (você)" if u == uid else "") for u in allowed]
        linhas.append("/papel <número> dono|convidado (só o dono muda). Convidado: busca, vê e marca; não baixa nem configura.")
        return "\n".join(linhas)

    # -- Fila com prioridade (2.0 §21, melhoria 8) ---------------------------------------------------------------------
    def _mexer_na_fila(self, cmd: str, nome: str) -> str:
        if not nome.strip():
            return f"Uso: {cmd} <parte do nome do download> (veja os nomes no /fila)"
        try:
            ts = self.qbt.torrents()
        except QbtError as e:
            return str(e)
        achados = fila.achar(ts, nome)
        if not achados:
            return f"Nenhum download com \"{nome}\" no nome. /fila mostra a lista."
        if len(achados) > 1 and cmd == "/cancelar":
            return "Mais de um download combina; seja mais específico:\n" + "\n".join(f"• {t['name'][:60]}" for t in achados[:8])
        hs = [t["hash"] for t in achados]
        nomes = ", ".join(t["name"][:40] for t in achados[:3])
        try:
            if cmd in ("/prioriza", "/prioridade"):
                self.qbt.resume(hs)
                self.qbt.prioridade(hs, "topo")
                return f"Primeiro da fila agora: {nomes}."
            if cmd == "/pausar":
                self.qbt.pause(hs)
                return f"Pausado: {nomes}. /retomar {nome} volta."
            if cmd == "/retomar":
                self.qbt.resume(hs)
                return f"Retomado: {nomes}."
            self.qbt.delete(hs[0], delete_files=False)  # /cancelar: tira da fila; o que já baixou fica no disco
            return f"Cancelado: {nomes}. O que já tinha baixado continua na pasta de downloads."
        except QbtError as e:
            return str(e)

    # -- Commander Universal (2.0): aparelhos, biblioteca única, estados, o que jogar, surpresa ------------------------
    def _universal(self, cmd: str, args: list[str], uid: int | None = None) -> str | None:
        from . import universal as U
        P = self.paths
        perfil = str(uid) if uid is not None and self.papel(uid) != "dono" else None
        if cmd in ("/dispositivos", "/aparelhos"):
            try:  # o Deck sempre manda o próprio batimento na hora (os outros chegam pelos agentes)
                U.gravar_batimento(P, U.batimento_deck(P))
            except Exception as e:  # noqa: BLE001 - mostra o que já sabe
                self.log(f"batimento do deck falhou: {e}")
            return U.texto_dispositivos(P)
        filtros = {"/meusjogos": "", "/instalados": "", "/zerados": "zerados", "/pendentes": "pendentes",
                   "/jogando": "jogando", "/favoritos": "favoritos", "/traduzidos": "pt", "/arquivados": "arquivados"}
        if cmd in filtros:
            itens = U.filtrar(U.biblioteca(P, perfil=perfil), (filtros[cmd] + " " + " ".join(args)).strip())
            if not itens:
                return "Nada com esse filtro. Ex.: /meusjogos psp · /instalados rg505 · /zerados · /pendentes"
            topo = f"{len(itens)} jogo(s)" + (f" — {' '.join(args)}" if args else "") + ":"
            linhas = [U.linha(x) for x in itens[:40]]
            extra = f"\n… e mais {len(itens) - 40}. Filtre: /meusjogos <console|aparelho|nome>" if len(itens) > 40 else ""
            return topo + "\n" + "\n".join(linhas) + extra
        if cmd == "/marcar":
            txt = " ".join(args)
            if "=" not in txt:
                return ("Uso: /marcar <jogo> = <estado>\nEstados: " + ", ".join(U.ESTADOS) +
                        " (ou limpar). Também vale escrever: zerei Okami")
            jogo, estado = (x.strip() for x in txt.rsplit("=", 1))
            msg, cands = U.marcar(P, jogo, estado, perfil)
            if cands:
                return msg + "\n" + "\n".join(f"• {c['titulo']} ({U.CONSOLES.get(c['console'], c['console'])})" for c in cands) + \
                    "\nMande de novo com o nome completo."
            return msg
        if cmd in ("/verificar", "/dats"):  # conferência por No-Intro/Redump (OE-11-27)
            from . import dat
            from .remove import find
            if cmd == "/dats" or args[:1] == ["dats"]:
                resto = args[1:] if cmd == "/verificar" else args
                if resto[:1] == ["baixar"] and len(resto) > 1:
                    try:
                        return dat.baixar_redump(P, resto[1].lower())
                    except Exception as e:  # noqa: BLE001
                        return f"Não consegui baixar a lista agora ({type(e).__name__})."
                return "Uso: /dats baixar <console> (ps2, psx, psp, gc, wii, dc, saturn, segacd)"
            nome = " ".join(args)
            ids = find(self._map(), nome) if nome else []
            if len(ids) != 1:
                return "Uso: /verificar <jogo>" if not nome else ("Não achei esse jogo." if not ids else
                       "Qual deles? " + ", ".join(self._map()[g]["title"] for g in ids[:6]))
            e = self._map()[ids[0]]
            r = dat.verificar(P, e.get("rom", ""))
            marca = {"original": "✅ Original", "nao_esta": "⚠️ Não está nas listas", "sem_dat": "ℹ️ Sem lista"}.get(r["situacao"], "❌")
            return f"{e['title']}: {marca} — {r['detalhe']}"
        if cmd == "/cheats":  # cheats da base do RetroArch, pelo nome exato do jogo
            from . import cheats_servico as CS
            from .remove import find
            nums = [int(x) for x in args if x.isdigit()]
            nome = " ".join(x for x in args if not x.isdigit() and x.lower() not in ("ligar", "desligar", "nenhum"))
            ids = find(self._map(), nome) if nome else []
            if len(ids) != 1:
                return "Uso: /cheats <jogo> (lista) · /cheats <jogo> ligar 1 3 · /cheats <jogo> nenhum" if not nome else \
                    ("Não achei esse jogo." if not ids else "Qual deles? " + ", ".join(self._map()[g]["title"] for g in ids[:6]))
            e = self._map()[ids[0]]
            if "nenhum" in [x.lower() for x in args] or "ligar" in [x.lower() for x in args]:
                return CS.aplicar(e.get("console"), e["title"], e.get("rom", ""), {n - 1 for n in nums})["texto"] \
                    if "nenhum" in [x.lower() for x in args] or nums else "Diga os números: /cheats <jogo> ligar 1 3"
            r = CS.listar(e.get("console"), e["title"], e.get("rom", ""))
            if not r["ok"]:
                return r["erro"]
            linhas = [f"Cheats de {e['title']}:"] + [f"{c['i'] + 1}. {c['nome']}" + (" ✅" if c["ativo"] else "")
                                                     for c in r["cheats"][:60]]
            linhas.append(f"/cheats {nome} ligar <números> · /cheats {nome} nenhum (vale ao abrir o jogo de novo)")
            return "\n".join(linhas)
        if cmd == "/comparar":  # comparador de versões (2.0 §11)
            from . import descobrir, dispositivos, universal
            nome = " ".join(args)
            if not nome:
                return "Uso: /comparar <jogo> — ex.: /comparar god of war ghost of sparta"
            try:
                qid, vs = descobrir.versoes(P, nome)
            except Exception as e:  # noqa: BLE001
                return f"Não consegui consultar agora ({type(e).__name__})."
            if not qid:
                return f"Não achei \"{nome}\" no Wikidata. Tente o nome em inglês."
            if not vs:
                return "Achei o jogo, mas o Wikidata não diz em que plataformas ele saiu."
            bib = universal.biblioteca(P)
            linhas = [f"Versões de {nome}:"]
            for v in vs:
                nota = (f"nota {v['nota']} nesta versão" if v["nota"] else
                        f"nota geral {v['nota_geral']} (sem nota desta versão)" if v["nota_geral"] else "sem nota")
                ap = []
                for d, nome_d in (("deck", "Deck"), ("rg505", "RG505")):
                    c = {"mastersystem": "sms", "3ds": "n3ds"}.get(v["console"], v["console"])
                    nivel, _ = dispositivos.compatibilidade(d, c)
                    ap.append(f"{nome_d} {dispositivos.SIMBOLO.get(nivel, '?')}")
                tem = [x for x in universal.achar(bib, nome) if x["console"] == v["console"]]
                linhas.append(f"• {rotulo(v['console'])} — {nota} — {' · '.join(ap)}" + (" — você tem" if tem else ""))
            linhas.append("Notas: Metacritic pelo Wikidata (documentado). ✅/⚠️/❌ dos aparelhos: política de cada "
                          "aparelho (estimativa), não medição deste jogo; /desempenho <jogo> mostra o que já foi medido.")
            return "\n".join(linhas)
        if cmd == "/portsnovos":
            from . import ports_radar
            return ports_radar.texto(P)
        if cmd == "/multiplayer":  # preparar partida com o irmão (2.0 §30)
            from . import familia_servico as F, multiplayer as M, netplay
            meus = M.meus_jogos(P)
            try:
                online = F.online(P)
                cat = F.catalogo_do_par(P)["jogos"] if online else F.catalogo_guardado(P)["jogos"]
            except (ValueError, RuntimeError):
                online, cat = None, F.catalogo_guardado(P)["jogos"]
            if not args:
                return M.lista(meus, cat)
            return M.preparar(P, " ".join(args), online, cat, netplay.ip_tailscale(), meus)
        if cmd == "/desempenho":  # Smart Performance: o que foi aprendido do jogo (2.0 §12)
            from . import desempenho
            from .remove import find
            nome = " ".join(args)
            ids = find(self._map(), nome) if nome else []
            if len(ids) != 1:
                return "Uso: /desempenho <jogo>" if not nome else ("Não achei esse jogo." if not ids else
                       "Qual deles? " + ", ".join(self._map()[g]["title"] for g in ids[:6]))
            e = self._map()[ids[0]]
            return desempenho.texto(P, ids[0], e.get("title", ids[0]), e.get("console"))
        if cmd in ("/emuladores", "/emulador"):  # Update Guardian 2.0 (2.0 §16)
            from . import emuladores, guardiao
            g = guardiao.Guardiao(Path.home(), P.data / "guardiao")
            if cmd == "/emuladores" or not args:
                return emuladores.texto(estado=g.estado)
            acao, nome = args[0].lower(), " ".join(args[1:])
            if not nome:
                return "Uso: /emulador fixar|liberar|voltar <nome> (veja os nomes em /emuladores)"
            if acao in ("fixar", "liberar"):
                return emuladores.fixar(nome, acao == "fixar")
            if acao == "voltar":
                if ops.game_running():
                    return "Feche o jogo antes de trocar a versão do emulador."
                return emuladores.voltar(nome, g)
            return "Uso: /emulador fixar|liberar|voltar <nome>"
        if cmd in ("/franquia", "/serie"):
            from . import descobrir, universal
            nome = " ".join(args)
            if not nome:
                return "Uso: /franquia <nome> — ex.: /franquia god of war"
            try:
                qid, js = descobrir.franquia(P, nome)
            except Exception as e:  # noqa: BLE001
                return f"Não consegui consultar agora ({type(e).__name__})."
            if not js:
                return f"Não achei a série \"{nome}\" no Wikidata. Tente o nome em inglês."
            bib = universal.biblioteca(P)
            linhas = [f"{nome.title()}: {len(js)} jogo(s), em ordem de lançamento (Wikidata):"]
            proximo = None
            for j in js:
                meus = universal.achar(bib, j["nome"])
                marca = ""
                if meus:
                    est = meus[0].get("estado")
                    marca = " ✅ zerado" if est == "zerado" else " 🎮 você tem"
                elif proximo is None:
                    proximo = j["nome"]
                plats = f" — {j['plataformas'][:60]}" if j["plataformas"] else ""
                linhas.append(f"{j['ano'] or '?'} · {j['nome']}{plats}{marca}")
            linhas.append("Fonte: Wikidata, que às vezes não tem todos os jogos nem todas as plataformas. A ordem da história não aparece: o Wikidata não informa de forma confiável.")
            if proximo:
                self.next_buttons = [(f"🔎 {proximo[:30]}", f"/busca {proximo[:50]}")]
            return "\n".join(linhas)
        if cmd in ("/parecidos", "/parecido"):
            from . import descobrir, universal
            if not args:
                return "Uso: /parecidos <jogo> [plataforma] — ex.: /parecidos devil may cry 3 ps2"
            console = next((c for c in (a.lower() for a in args[-1:]) if c in descobrir.PLATAFORMA_WD), None)
            nome = " ".join(args[:-1] if console else args)
            try:
                qid, js = descobrir.parecidos(P, nome, console)
            except Exception as e:  # noqa: BLE001 - Wikidata fora do ar
                return f"Não consegui consultar agora ({type(e).__name__}). Tente de novo em instantes."
            if not qid:
                return f"Não achei \"{nome}\" no Wikidata. Tente o nome em inglês (ex.: devil may cry 3)."
            if not js:
                return "Achei o jogo, mas o Wikidata não tem gênero dele para comparar."
            bib = universal.biblioteca(P)
            linhas = [f"Parecidos com {nome}" + (f" no {rotulo(console)}" if console else "") + " (Wikidata):"]
            for i, j in enumerate(js, 1):
                tem = " — você tem" if universal.achar(bib, j["nome"]) else ""
                linhas.append(f"{i}. {j['nome']} ({j['motivo']}){tem}")
            linhas.append("Mande o nome para procurar e baixar.")
            self.next_buttons = [(f"🔎 {j['nome'][:28]}", f"/busca {j['nome'][:50]}") for j in js[:6]]
            return "\n".join(linhas)
        if cmd == "/viagem":
            from . import viagem
            if args[:1] and args[0].lower() in ("fim", "acabou", "voltei", "desligar"):
                return viagem.encerrar(P)
            if not args or not args[0].isdigit():
                return "Uso: /viagem <dias> [jogo1, jogo2, …] — confere o Deck e pausa atualizações até a volta · /viagem fim"
            return viagem.preparar(P, min(int(args[0]), 60), " ".join(args[1:]))
        if cmd in ("/desejo", "/desejos"):
            from . import desejos
            if not args:
                return desejos.texto(P)
            if args[0].lower() in ("tirar", "remover"):
                return desejos.remover(P, " ".join(args[1:]))
            return desejos.adicionar(P, " ".join(args))
        if cmd in ("/resumo", "/diario"):
            from . import diario
            if args[:1] == ["semanal"] and len(args) > 1:
                c = diario.definir(P, ligado=args[1].lower() in ("sim", "s", "liga"))
                return "Resumo semanal " + ("ligado: domingo às 20h." if c["ligado"] else "desligado.")
            dias = int(args[0]) if args[:1] and args[0].isdigit() else 7
            return diario.resumo(P, self.qbt, dias=min(max(dias, 1), 365))
        if cmd == "/silencioso":
            from . import silencioso
            if args[:1] and args[0].lower() in ("sim", "nao", "não", "liga", "desliga"):
                silencioso.definir(P, ligado=args[0].lower() in ("sim", "liga"))
            elif args[:1] == ["limite"] and len(args) > 1 and args[1].replace(",", ".").replace(".", "", 1).isdigit():
                silencioso.definir(P, limite_kib=max(256, int(float(args[1].replace(",", ".")) * 1024)))
            return silencioso.texto(P)
        if cmd in ("/parear", "/revogar"):  # aparelhos do app (Commander Mobile): código de uso único / cortar acesso
            from . import api
            nome = (args[:1] or [""])[0].lower()
            if not U._ID.match(nome or "-"):
                return f"Uso: {cmd} <nome do aparelho> (ex.: {cmd} poco)"
            if cmd == "/revogar":
                return f"Acesso do {nome} cortado." if api.revogar(P, nome) else f"{nome} não tinha acesso."
            destino = ("Abra o Commander Web e envie o código uma única vez." if nome in ("navegador", "browser", "web")
                        else "Digite no app Deck Commander do aparelho.")
            return (f"Código para parear o {nome}: {api.novo_codigo(P, nome)}\nVale 10 minutos e uma vez só. "
                    + destino)
        if cmd in ("/trazer_rg505", "/dorg505"):  # RG505 -> Deck (o PC copia)
            from . import trazer_rg505 as T
            if not args:
                return T.texto(P)
            msg, cands = T.pedir(P, " ".join(args))
            if cands:
                return msg + "\n" + "\n".join(f"• {c['titulo']} ({U.CONSOLES.get(c['console'], c['console'])})" for c in cands)
            return msg
        if cmd == "/instalar":
            txt = " ".join(args)
            jogo, _, destino = txt.rpartition("=") if "=" in txt else (txt, "", "rg505")
            if not jogo.strip():
                return "Uso: /instalar <jogo> = rg505 (ou escreva: instala Okami no RG505)"
            msg, cands = U.pedir_instalacao(P, destino.strip().lower() or "rg505", jogo.strip())
            if cands:
                return msg + "\n" + "\n".join(f"• {c['titulo']} ({U.CONSOLES.get(c['console'], c['console'])})" for c in cands)
            return msg
        if cmd in ("/oquejogar", "/sugestao"):
            sug = U.o_que_jogar(P)
            if not sug:
                return "Não achei nada para sugerir: marque jogos com /marcar <jogo> = quero"
            motivo = {"jogando": "você está jogando", "pausado": "pausado", "quero": "na sua lista de quero jogar"}
            return "Para agora:\n" + "\n".join(
                f"{i}. {U.linha(x)}" + (f" ({motivo[x['estado']]})" if x.get("estado") in motivo else " (ainda não aberto)")
                for i, x in enumerate(sug, 1))
        if cmd == "/surpresa":
            x = U.surpresa(P, " ".join(args))
            if not x:
                return "Nenhum jogo com esse filtro (zerados, abandonados e arquivados ficam de fora)."
            self.next_buttons = [("Sortear outro", ("/surpresa " + " ".join(args)).strip())]
            return "Que tal: " + U.linha(x)
        return None

    # -- mensagens sem "/" (console em texto, .torrent, magnet solto) ----------
    def handle_message(self, m: dict) -> str | None:
        uid, chat = m["from"]["id"], m["chat"]["id"]
        self._msg_atual = m.get("message_id")  # para apagar a mensagem com chave depois de guardar
        text = m.get("text") or ""
        if text.startswith("/"):
            return self.handle(uid, chat, text)
        if uid not in self.cfg["allowed"]:
            return "Acesso negado. Pareie com /start <código> (o código é gerado no Deck)."
        if self.limited(uid):
            return "Calma 🙂 muitos comandos por minuto."
        if self.papel(uid) == "convidado" and (m.get("document") or "magnet:" in text):
            return "Seu perfil é convidado: mandar torrent ou link para baixar fica com o dono."
        self.cfg["notify_chat"] = chat
        yes_no = text.strip().lower().strip("!.")
        if yes_no in ("sim", "s", "não", "nao", "n"):
            if self.cfg.get("pergunta_op"):
                return self.handle(uid, chat, yes_no)
            q = self.cfg.get("sim_nao") or {}
            if q.get("chat") == chat and time.time() - q.get("at", 0) < 3600:
                self.cfg.pop("sim_nao"); self.save_cfg()
                return self.handle(uid, chat, q["sim"] if yes_no in ("sim", "s") else q["nao"])
            return "Não tem nenhuma pergunta aberta agora. Se for de uma mensagem antiga, mande o comando de novo (/help)."
        from . import universal
        intencao = universal.intencao(text) if text and not m.get("document") else None
        if intencao:  # frase comum ("quais aparelhos estão ligados?") vira o comando equivalente
            return self.handle(uid, chat, intencao)
        pend = self.cfg.setdefault("pending_console", {})
        pedido = self.cfg.setdefault("catalogo", {}).get(str(uid))
        doc = m.get("document")
        caption = m.get("caption") or ""
        foto = (m.get("photo") or [None])[-1] or (doc if doc and str(doc.get("mime_type", "")).startswith("image/") else None)
        if foto and caption.strip().lower().startswith("/corrigir"):
            return self._corrigir_foto(foto, caption)
        # A plataforma responde ao pedido por nome antes do fluxo antigo de
        # console/torrent. Assim "DMC3" -> "PS2" não troca a categoria de um
        # download anterior por engano.
        escolhido = parse_console(text)
        escolha_exata = next((c for rx, c in ALIASES if re.fullmatch(rf"\s*(?:{rx})\s*", text, re.I)), None)
        if re.fullmatch(r"\s*(?:pc|computador|windows)\s*", text, re.I):
            escolha_exata = "pc"
        if pedido and not doc and escolha_exata and (
                time.time() - pedido.get("at", 0) < PENDING_TTL or pedido.get("status") == "waiting_source"):
            if escolha_exata == "switch2":
                return "Switch 2 ainda é experimental no Deck; escolha outra plataforma ou use PC/Switch."
            pedido.update(console=escolha_exata, chat=chat, status="waiting_source",
                          next_retry_at=time.time() + 900)
            self.save_cfg()
            from . import catalogo_downloads
            diretos = catalogo_downloads.pesquisar(self.paths, pedido["titulo"], escolha_exata)
            if len(diretos) == 1:
                return self._agendar_catalogo(uid, chat, diretos[0])
            from . import familia_servico
            candidatos = [j for j in familia_servico.catalogo_guardado(self.paths).get("jogos", [])
                          if j.get("titulo", "").casefold() == pedido.get("titulo", "").casefold()
                          and j.get("console") == escolha_exata and valid_magnet(j.get("magnet", ""))]
            if len(candidatos) == 1:
                if ops.in_safe_mode(self.paths):
                    return "Safe-mode ativo; nenhum download foi iniciado."
                j = candidatos[0]
                if self._already(j["titulo"], escolha_exata):
                    return "Esse jogo já parece estar na biblioteca ou na fila; não baixei outra cópia."
                try:
                    resultado = familia_servico.puxar(self.paths, self.qbt, j["gid"])
                except Exception as e:  # noqa: BLE001 — par fora da rede, falha de transferência ou do qBittorrent
                    self.log(f"falha ao puxar catálogo compartilhado: {type(e).__name__}")
                    return "Não consegui iniciar pelo catálogo compartilhado; confira a conexão com o outro Deck."
                self.cfg["catalogo"].pop(str(uid), None)
                self.save_cfg()
                return resultado
            if len(candidatos) > 1:
                return "Há mais de uma versão nesse console. Use /familia jogos para escolher a versão exata."
            return self._pesquisar_catalogo(uid, pedido)
        if pedido and pedido.get("status") != "waiting_source" and time.time() - pedido.get("at", 0) >= PENDING_TTL:
            self.cfg["catalogo"].pop(str(uid), None)
            self.save_cfg()
        sp = re.search(r"https?://open\.spotify\.com/(?:intl-[a-z]+/)?(playlist|album|artist|track)/[A-Za-z0-9]+\S*", text)
        if sp:  # link do Spotify colado: vira playlist rápida (nome = o resto da mensagem)
            return self._guardar_playlist(text[:sp.start()] + " " + text[sp.end():], sp.group(0))
        mm = MAGNET_RX.search(text)
        if mm:  # magnet colado, sozinho ou junto do console ("Switch magnet:?…")
            rest = (text[:mm.start()] + " " + text[mm.end():]).strip()
            found = parse_console(rest) if rest else None
            if rest and not found and len(rest) <= 24:
                return f"Não conheço o console \"{rest}\". Não baixei.\n{UNKNOWN_CONSOLE}"
            from . import dedup
            c, aviso = self._escolher_console(uid, found, dedup.magnet_name(mm.group(0)))
            if c:
                pend.pop(str(uid), None)
            r = self.handle(uid, chat, f"/add {c} {mm.group(0)}" if c else f"/add {mm.group(0)}")
            return r + aviso if aviso and isinstance(r, str) and r.startswith("Adicionado") else r
        if doc:
            name = doc.get("file_name") or "arquivo"
            if not name.lower().endswith(".torrent"):
                return f"Recebi {name}, mas só sei usar arquivos .torrent."
            if (doc.get("file_size") or 0) > 5 * 1024 * 1024:
                return "Esse .torrent é grande demais (>5 MB) — não parece um .torrent válido."
            if ops.in_safe_mode(self.paths):
                return "Safe-mode ativo."
            try:
                info = self.call("getFile", file_id=doc["file_id"])
                with urllib.request.urlopen(f"https://api.telegram.org/file/bot{self.token}/{info['file_path']}",
                                            timeout=60) as r:
                    data = r.read()
            except Exception as e:  # noqa: BLE001 — rede caiu no meio
                self.log(f"falha ao baixar o .torrent {name}: {type(e).__name__}")
                return f"❌ Não consegui pegar o arquivo {name} do Telegram (internet?). Encaminhe de novo daqui a pouco."
            if not looks_like_torrent(data):
                return f"{name} não é um .torrent válido (parece outro tipo de arquivo renomeado). Não baixei."
            from . import dedup
            interno = dedup.torrent_name(data)
            console, aviso = self._escolher_console(uid, parse_console(caption) or parse_console(name), interno)
            if console == "switch2":
                return "Switch 2 ainda não é suportado no Deck (o Lichii é experimental). Não baixei."
            cat = console or "auto"
            dup = self._already(interno or name, console)
            if dup:
                held = self.paths.state / "held.torrent"
                held.write_bytes(data)
                self.cfg["held"] = {"file": str(held), "fname": name, "cat": cat, "name": name, "at": time.time()}
                pend.pop(str(uid), None); self.save_cfg()
                return f"⚠️ Parece repetido: {dup}.\nNão baixei. Se quer mesmo assim (outra versão/idioma), mande /baixar"
            try:
                self.qbt.add_file(data, name, cat, str(Path(syncer._cfg(self.paths)["downloads_root"]) / cat))
            except QbtError as e:
                return f"❌ {e}"
            pend.pop(str(uid), None)
            h = dedup.info_hash(data)
            if console:
                self.cfg.get("sem_console", {}).pop(str(uid), None)
            else:
                self._lembrar_sem_console(uid, h, name[:-8])
            self.save_cfg()
            self.log(f"{uid}: torrent {name} ({cat})")
            if console:
                fim = f"\nConsole errado? /console {h[:8]} <console>" if h else ""
                return f"⬇️ Baixando {name[:-8]} ({rotulo(cat)}). Aviso aqui quando terminar." + aviso + fim \
                    + self._power_note()
            return (f"⬇️ Baixando {name[:-8]}. Não sei o console: responda só o nome dele (ex.: PS1)."
                    + self._power_note())
        # Fora de links e arquivos, só uma mensagem que seja inteiramente o
        # nome do console é seleção de console. "Mario Kart Wii", por exemplo,
        # é um título, não uma resposta "Wii".
        sid_recente = (self.cfg.get("ultima_busca") or {}).get(str(uid))
        if escolha_exata and sid_recente:  # "PS2" sozinho logo depois de uma busca = filtrar a lista
            from . import busca
            s = busca.sessao(self.cfg, sid_recente, uid)
            if s and not s["consulta"].get("console"):
                return self._comando_busca(uid, chat, "/bf", [sid_recente, escolha_exata])
        c = escolha_exata if escolha_exata != "pc" else None
        # Não trate nomes inequívocos de plataformas ainda não suportadas como
        # título de jogo: a resposta precisa continuar clara (PS5 não vira
        # uma busca por um suposto jogo chamado "PlayStation 5").
        if re.fullmatch(r"\s*(?:swich|(?:ps|playstation)\s*[4-9]|xbox\s*(?:one|series\s*[xs]?))\s*", text, re.I):
            return f"Não conheço o console \"{text.strip()}\".\n{UNKNOWN_CONSOLE}"
        if c == "switch2":
            return "Switch 2 ainda não é suportado no Deck (o Lichii é experimental)."
        if c:
            r = self._console_do_ultimo(uid, c)
            if r:
                return r
            pend[str(uid)] = {"console": c, "at": time.time()}; self.save_cfg()
            from . import descobrir
            if c in descobrir.PLATAFORMA_WD:
                self._iniciar_descoberta(uid, chat, {"console": c, "genero": None})
                return (f"⭐ Buscando os jogos mais bem avaliados de {rotulo(c)}…\n"
                        f"(Se for encaminhar um .torrent ou magnet agora: próximo .torrent ou magnet = {c}.)")
            return f"Ok, próximo .torrent ou magnet = {c}. Pode encaminhar."
        if re.fullmatch(r"\s*(?:ports?|ports? nativos?)\s*", text, re.I):
            return self._iniciar_ports(uid, chat)
        from . import descobrir
        pedido_desc = descobrir.interpretar(text)
        if pedido_desc:
            return self._iniciar_descoberta(uid, chat, pedido_desc)
        import re as _re
        if _re.search(r"\w", text) and _re.fullmatch(r"\s*[\w .:'-]{2,80}\s*", text) and len(text.split()) <= 8 and not _re.search(
                r"(?i)\b(ok|oi|ol[aá]|valeu|obrigad[oa]|blz|beleza|sim|n[aã]o|bom dia|boa (tarde|noite)|kk+|haha)\b", text):
            return self._iniciar_busca(uid, text, chat)
        return None  # conversa comum: ignora

    # -- busca multiplataforma (dc/busca.py) -------------------------------------------------------
    def _iniciar_busca(self, uid: int, texto: str, chat: int | None) -> str:
        from . import busca
        texto = " ".join((texto or "").split())[:120]
        texto = re.sub(r"^(?:baixa|baixar|download|instala|instalar|quero jogar|procura|procurar)\s+", "", texto, flags=re.I)
        texto = re.sub(r"\s+(?:pra|para) mim$", "", texto, flags=re.I).strip()
        q = busca.interpretar(texto)
        if not q["termos"]:
            return "Diga o nome do jogo (ex.: god ou god psp)."
        anterior = self.buscas.get(uid)
        if anterior and not anterior["future"].done():
            return f"Ainda estou pesquisando «{anterior['texto']}». Mando a lista assim que terminar."
        self.buscas[uid] = {"texto": texto, "chat": chat, "vigia": False,
                            "future": self.search_pool.submit(busca.pesquisar, self.paths, texto)}
        alvo = f" ({rotulo(q['console'])})" if q.get("console") else " em todas as plataformas"
        return f"🔎 Pesquisando «{q['termos']}»{alvo}…"

    # -- ports nativos (dc/ports_nativos.py) ---------------------------------------------------------
    # -- configuração pelo bot (capas, conquistas, checklist) --------------------------------------
    def _apagar_mensagem_atual(self, chat: int) -> None:
        """A chave colada no chat é apagada logo depois de guardada (não fica no histórico do Telegram)."""
        mid = getattr(self, "_msg_atual", None)
        if mid:
            try:
                self.call("deleteMessage", chat_id=chat, message_id=mid)
            except Exception:  # noqa: BLE001, S110 — se o Telegram não deixar, só não apaga
                pass

    def _configurar_capas(self, chat: int, args: list[str]) -> str:
        from .telegram_setup import save_secret
        if not args:
            tem = (self.paths.secrets / "steamgriddb").exists()
            return (("✅ Chave das capas já configurada. Para trocar: " if tem else "🖼️ Capas dos jogos (grátis):\n")
                    + "1. Abra https://www.steamgriddb.com e entre com a conta Steam (Login → Steam).\n"
                    "2. Abra https://www.steamgriddb.com/profile/preferences/api e toque em Generate API Key.\n"
                    "3. Copie a chave e mande aqui: /capas SUA_CHAVE\n"
                    "Eu confiro, guardo só no Deck, apago a sua mensagem do chat e já começo a baixar as capas.")
        chave = re.sub(r"\s+", "", " ".join(args))
        if not re.fullmatch(r"[A-Za-z0-9]{20,64}", chave):
            self._apagar_mensagem_atual(chat)
            return "Isso não parece a chave do SteamGridDB (são letras e números, sem espaços). Confira e mande de novo."
        try:
            req = urllib.request.Request("https://www.steamgriddb.com/api/v2/search/autocomplete/mario",
                                         headers={"Authorization": f"Bearer {chave}", "User-Agent": "DeckCommander"})
            with urllib.request.urlopen(req, timeout=20) as r:
                ok = json.loads(r.read(1024 * 1024)).get("success") is True
        except urllib.error.HTTPError as e:
            ok = False if e.code in (401, 403) else None
        except OSError:
            ok = None
        self._apagar_mensagem_atual(chat)
        if ok is False:
            return "O SteamGridDB recusou essa chave. Gere de novo no site e mande /capas NOVA_CHAVE."
        if ok is None:
            return "Não consegui falar com o SteamGridDB agora (internet?). Mande /capas de novo daqui a pouco."
        save_secret(self.paths, "steamgriddb", chave)
        from pathlib import Path as _P
        raiz = _P(__file__).resolve().parents[1]
        subprocess.run(["systemd-run", "--user", "--collect", "--unit", f"dc-capas-{int(time.time())}",
                        "--working-directory", str(raiz), "python3", "-m", "dc", "artwork"],
                       capture_output=True, check=False)
        return "✅ Chave das capas guardada (e sua mensagem apagada). Já estou baixando as capas dos jogos; aparecem na biblioteca em alguns minutos."

    def _configurar_conquistas(self, chat: int, args: list[str]) -> str:
        from . import conquistas
        if len(args) < 2:
            return ("🏆 RetroAchievements (conquistas dos jogos retrô):\n"
                    "1. Crie a conta grátis em https://retroachievements.org (ou entre na sua).\n"
                    "2. Abra https://retroachievements.org/settings e copie a Web API Key (seção Keys).\n"
                    "3. Mande aqui: /conquistas configurar SEU_USUARIO SUA_CHAVE\n"
                    "Eu confiro no site, guardo só no Deck e apago a sua mensagem do chat.")
        try:
            msg = conquistas.salvar(self.paths, args[0], " ".join(args[1:]))
        except ValueError as e:
            self._apagar_mensagem_atual(chat)
            return f"❌ {e}"
        self._apagar_mensagem_atual(chat)
        return f"✅ {msg} (sua mensagem com a chave foi apagada). Veja com /conquistas."

    def _checklist_configuracao(self) -> str:
        from . import atualizar, conquistas
        s = self.paths.secrets
        itens = [
            ("Telegram (este bot)", True, ""),
            ("Capas dos jogos", (s / "steamgriddb").exists(), "/capas"),
            ("Conquistas (RetroAchievements)", bool(conquistas.credenciais(self.paths)), "/conquistas configurar"),
            ("Atualização automática", atualizar.automatica_ligada(self.paths), "/atualizar automatico sim"),
            ("Saves na nuvem (Google Drive)", (self.paths.config / "rclone.conf").exists(), "pelo PC: tools/pc/nuvem-google.ps1"),
            ("Acesso remoto (Tailscale)", bool(shutil.which("tailscale") or Path("/opt/tailscale/tailscale").exists()), "ver o guia de instalação"),
        ]
        linhas = ["⚙️ Configuração do Deck Commander"]
        botoes = []
        for nome, ok, como in itens:
            linhas.append(f"{'✅' if ok else '⬜'} {nome}" + ("" if ok or not como else f" — {como}"))
            if not ok and como.startswith("/"):
                botoes.append((f"Configurar: {nome[:30]}", como.split()[0]))
        self.next_buttons = botoes
        return "\n".join(linhas)

    def _iniciar_ports(self, uid: int, chat: int) -> str:
        from . import ports_nativos
        if uid in self.ports_pedidos and not self.ports_pedidos[uid]["future"].done():
            return "Ainda estou consultando os ports. Já mando."
        ports = ports_nativos.catalogo(self.paths)
        self.ports_pedidos[uid] = {"chat": chat, "future": self.search_pool.submit(
            ports_nativos.releases, self.paths, ports)}
        return "🛠️ Conferindo as últimas versões dos ports nativos…"

    def notify_ports(self) -> None:
        for uid, d in list(self.ports_pedidos.items()):
            if not d["future"].done():
                continue
            self.ports_pedidos.pop(uid)
            try:
                cache = d["future"].result()
            except Exception as e:  # noqa: BLE001
                self.log(f"ports: {e!r}")
                cache = {}
            self.send(d["chat"], self._lista_ports(cache))

    def _atualizar_port(self, pid: str, automatico: bool = False) -> str:
        from . import ports_atualizar
        e = ports_atualizar.ler_estado(self.paths).get(pid, {})
        if e.get("situacao") == "atualizando" and time.time() - e.get("at", 0) < 4 * 3600:
            return "Essa atualização já está rodando. Aviso quando terminar."
        pend = next((x for x in ports_atualizar.pendentes(self.paths) if x["id"] == pid), None)
        if not pend:
            return "Esse port já está na versão mais nova (ou não está instalado no Deck)."
        if not ports_atualizar.em_segundo_plano(pid):
            return "Não consegui iniciar a atualização agora. Tente de novo em instantes."
        ports_atualizar._gravar_estado(self.paths, pid, situacao="atualizando", de=pend["instalada"], para=pend["nova"])
        quem = "Atualizando sozinho" if automatico else "Atualizando"
        return (f"⬆️ {quem} {pend['jogo']}: {pend['instalada']} → {pend['nova']}. Leva alguns minutos (o port é "
                "recompilado com o seu jogo). Seus saves são copiados antes e conferidos depois. Aviso aqui quando terminar.")

    def _manter_entregas(self) -> None:
        """Retoma sozinho: downloads do catálogo à espera, entregas a aparelhos desligados e a importação diária
        das fontes autorizadas (nada disso depende de um novo pedido)."""
        from . import catalogo_downloads as CD, entregas_destino as ED
        try:
            store = Store(self.paths.db)  # conexão própria: roda no laço de manutenção, fora da thread do bot
            try:
                pend = store.conn.execute("SELECT COUNT(*) FROM operations WHERE type=? AND state='pending'",
                                          (CD.TYPE,)).fetchone()[0]
                if pend:
                    CD.iniciar(self.paths)
                ED.processar(self.paths, store)
            finally:
                store.close()
        except Exception as e:  # noqa: BLE001
            self.log(f"entregas: {type(e).__name__}: {e}")
        agora = time.time()
        if agora - getattr(self, "_import_autorizado", 0) > 3600:
            self._import_autorizado = agora
            threading.Thread(target=self._importar_autorizado, daemon=True).start()

    def _importar_autorizado(self) -> None:
        from . import catalogo_autorizado, telegram_inventario
        try:
            catalogo_autorizado.importar_se_preciso(self.paths)
        except Exception as e:  # noqa: BLE001
            self.log(f"catálogo autorizado: {type(e).__name__}")
        try:  # catálogo próprio de cada bot distribuidor (uma vez por dia)
            telegram_inventario.importar_se_preciso(self.paths)
        except Exception as e:  # noqa: BLE001
            self.log(f"catálogo do Telegram: {type(e).__name__}")

    def notify_dispositivos(self) -> None:
        """Resultado das instalações em outros aparelhos (fila do RG505, feita pelo agente no PC)."""
        from . import universal
        self._manter_entregas()
        if self.cfg.get("notify_chat"):
            for m in universal.processar_encaminhamentos(self.paths):
                self.send(self.cfg["notify_chat"], m)
            fila = self.paths.data / "pedidos-painel.json"  # downloads pedidos pelo painel do Decky
            if fila.exists():
                pedidos = json.loads(fila.read_text("utf-8") or "[]")
                fila.unlink()
                for x in pedidos:
                    msg = self._baixar_resultado(0, self.cfg["notify_chat"], x["r"], "deck")
                    self.send(self.cfg["notify_chat"], f"Pelo painel do Deck: {msg}")
            for m in universal.alertas(self.paths):
                self.send(self.cfg["notify_chat"], m)
            from . import diario
            if diario.hora_de_mandar(self.paths):
                diario.marcar_enviado(self.paths)  # antes de mandar: erro no envio não vira repetição em laço
                self.send(self.cfg["notify_chat"], diario.resumo(self.paths, self.qbt))
            for m in universal.avisos(self.paths, "rg505"):
                self.send(self.cfg["notify_chat"], m)
            from . import trazer_rg505
            for m in trazer_rg505.avisos(self.paths):
                self.send(self.cfg["notify_chat"], m)

    def notify_ports_atualizados(self) -> None:
        """Resultado das atualizações que rodaram em segundo plano (dc/ports_atualizar.py)."""
        from . import ports_atualizar
        estado = ports_atualizar.ler_estado(self.paths)
        for pid, e in estado.items():
            if e.get("avisar") and e.get("mensagem") and self.cfg.get("notify_chat"):
                self.send(self.cfg["notify_chat"], e["mensagem"])
                ports_atualizar._gravar_estado(self.paths, pid, avisar=False)

    def notify_native_engine(self) -> None:
        """Entrega mudanças novas do laboratório pelo mesmo canal de avisos do bot."""
        chat = self.cfg.get("notify_chat")
        if not chat:
            return
        from .native import avisos
        for aviso in avisos.coletar(self.paths):
            self.send(chat, aviso)

    def _lista_ports(self, cache: dict) -> str:
        from . import ports_atualizar, ports_nativos, transferir
        mapa = transferir.carregar_mapa()
        linhas = ["🛠️ Ports nativos (jogo recompilado para PC — roda sem emulador)"]
        botoes = []
        ports = ports_nativos.catalogo(self.paths)
        ordem = {"serve": 0, "parcial": 1, "ferramenta": 3, "sem": 4}
        ports.sort(key=lambda p: (not ports_nativos.na_biblioteca(p, mapa), ordem.get(p.get("situacao"), 2), p["jogo"]))
        for p in ports:
            c = cache.get(p["id"], {})
            marcas = [ports_nativos.SITUACAO.get(p.get("situacao"), p.get("situacao", ""))]
            if c.get("versao"):
                marcas.append(f"{c['versao']} ({c.get('data') or '?'})" + (" prévia" if c.get("previa") else ""))
            elif c.get("erro"):
                marcas.append(c["erro"])
            marcas.append("🐧 Linux" if c.get("linux") else "sem build Linux pronta" if c.get("versao") else "")
            pend = next((x for x in ports_atualizar.pendentes(self.paths, cache) if x["id"] == p["id"]), None)
            if pend:
                marcas.append(f"⬆️ {pend['instalada']} → {pend['nova']}")
                botoes.append((f"⬆️ Atualizar {p['jogo'][:30]}", f"/portatualizar {p['id']}"))
            if ports_nativos.no_deck(p, Path.home()):
                marcas.append("📥 instalado no Deck" + (" · atualiza sozinho" if p.get("instalacao") else ""))
            elif ports_nativos.na_biblioteca(p, mapa):
                marcas.append("🎮 você tem o jogo")
            linhas.append(f"• {p['jogo']} [{rotulo(p['console'])}]\n   " + " · ".join(m for m in marcas if m))
            botoes.append((f"ℹ️ {p['jogo'][:40]}", f"/port {p['id']}"))
        linhas.append("Aviso aqui quando sair versão nova de algum deles.")
        self.next_buttons = botoes
        return "\n".join(linhas)

    def _detalhe_port(self, pid: str) -> str:
        from . import ports_nativos, transferir
        p = next((x for x in ports_nativos.catalogo(self.paths) if x["id"] == pid), None)
        if not p:
            return "Port desconhecido. Mande ports para ver a lista."
        try:
            c = json.loads((self.paths.state / "ports-releases.json").read_text("utf-8")).get(pid, {})
        except (OSError, ValueError):
            c = {}
        tem = ports_nativos.na_biblioteca(p, transferir.carregar_mapa())
        linhas = [f"🛠️ {p['jogo']} [{rotulo(p['console'])}]",
                  f"Situação: {ports_nativos.SITUACAO.get(p.get('situacao'), p.get('situacao'))}",
                  f"Última versão: {c.get('versao') or '?'} ({c.get('data') or 'sem data'})"
                  + (" — prévia" if c.get("previa") else ""),
                  f"Linux/Deck: {'tem build' if c.get('linux') else 'sem build pronta (só Windows ou compilar)'}",
                  f"Precisa do jogo original: {p.get('dump', '—')}",
                  f"Você tem o jogo na biblioteca: {'sim' if tem else 'não'}"
                  + (" · já instalado no Deck" if ports_nativos.no_deck(p, Path.home()) else "")]
        if p.get("notas"):
            linhas.append(f"Observações: {p['notas']}")
        linhas.append(c.get("url") or f"https://github.com/{p['repo']}")
        self.next_buttons = [("◀ Lista de ports", "/ports")]
        return "\n".join(linhas)

    def _iniciar_descoberta(self, uid: int, chat: int, pedido: dict) -> str:
        from . import descobrir
        anterior = self.descobertas.get(uid)
        if anterior and not anterior["future"].done():
            return "Ainda estou montando a lista anterior. Já mando."
        self.descobertas[uid] = {"pedido": pedido, "chat": chat,
                                 "future": self.search_pool.submit(descobrir.melhores, self.paths, pedido["console"],
                                                                   tuple(pedido["genero"]) if pedido["genero"] else None)}
        return f"⭐ Montando os mais bem avaliados: {descobrir.titulo(pedido['console'], pedido['genero'], rotulo)}…"

    def notify_descobertas(self) -> None:
        for uid, d in list(self.descobertas.items()):
            if not d["future"].done():
                continue
            self.descobertas.pop(uid)
            try:
                jogos = d["future"].result()
            except Exception as e:  # noqa: BLE001 — Wikidata fora: diz, não finge lista vazia
                self.log(f"descoberta falhou: {e!r}")
                self.send(d["chat"], "❌ Não consegui consultar as notas agora (Wikidata fora do ar ou lento). Tente de novo em instantes.")
                continue
            self.cfg.setdefault("descobertas", {})[str(uid)] = {"pedido": d["pedido"], "jogos": jogos[:40], "at": time.time()}
            self.save_cfg()
            txt = self._pagina_descoberta(uid, ["0"])
            self.send(d["chat"], txt)

    def _pagina_descoberta(self, uid: int, args: list[str]) -> str:
        from . import descobrir
        s = (self.cfg.get("descobertas") or {}).get(str(uid))
        if not s or time.time() - s.get("at", 0) > 3600:
            return "Essa lista venceu. Mande de novo (ex.: ps2, fps, rpg psp)."
        jogos, pedido = s["jogos"], s["pedido"]
        genero = tuple(pedido["genero"]) if pedido["genero"] else None
        nome = descobrir.titulo(pedido["console"], genero, rotulo)
        if not jogos:
            return f"Não achei jogos com nota para {nome} no Wikidata."
        n = int(args[0]) if args and args[0].isdigit() else 0
        por, paginas = 8, (len(jogos) + 7) // 8
        n = max(0, min(n, paginas - 1))
        fatia = jogos[n * por:(n + 1) * por]
        linhas = [f"⭐ Mais bem avaliados — {nome}" + (f" (página {n + 1}/{paginas})" if paginas > 1 else "")]
        botoes: list = []
        for i, j in enumerate(fatia, 1 + n * por):
            nota = (f"{j['nota']}" + ("" if j["tipo_nota"] == "plataforma" else " geral")) if j.get("nota") else "sem nota"
            ano = f" ({j['ano']})" if j.get("ano") else ""
            linhas.append(f"{i}. {j['nome']}{ano} — {nota}")
            alvo = j["nome"] + (f" {pedido['console']}" if pedido["console"] else "")
            botoes.append((f"🔎 {i}. {j['nome'][:38]}", f"/busca {alvo}"))
        linhas.append("Nota do Metacritic pelo Wikidata (\"geral\" = sem a plataforma; \"sem nota\" = entre os mais "
                      "conhecidos). Toque em 🔎 para procurar onde baixar.")
        nav = []
        if n > 0:
            nav.append(("◀ Anterior", f"/dp {n - 1}"))
        if n + 1 < paginas:
            nav.append(("Próxima ▶", f"/dp {n + 1}"))
        if nav:
            botoes.append(nav)
        self.next_buttons = botoes
        return "\n".join(linhas)

    def notify_buscas(self) -> None:
        from . import busca
        for uid, b in list(self.buscas.items()):
            if not b["future"].done():
                continue
            self.buscas.pop(uid)
            texto, chat = b["texto"], b["chat"]
            try:
                resposta = b["future"].result()
            except Exception as e:  # noqa: BLE001 — a busca inteira quebrou: diz, não finge "nada encontrado"
                self.log(f"busca quebrou: {e!r}")
                if not b["vigia"]:
                    self.send(chat, f"❌ A pesquisa de «{texto}» falhou ({type(e).__name__}). Nada foi baixado; tente de novo.")
                continue
            if b["vigia"]:  # pedido guardado: só fala quando aparece algo
                if not resposta["resultados"]:
                    continue
                self.cfg.get("vigias", {}).pop(f"{uid}:{texto.casefold()}", None)
            sid = busca.nova_sessao(self.cfg, uid, resposta)
            self.save_cfg()
            txt, botoes = busca.pagina(self.cfg["buscas"][sid], sid, 0, rotulo)
            if b["vigia"]:
                txt = f"🔔 Apareceu resultado para o pedido guardado «{texto}».\n" + txt
            elif not resposta["resultados"]:
                botoes = botoes + [("🔔 Avisar quando aparecer", f"/avisar {texto}")]
            self.send(chat, txt, botoes)

    def _comando_busca(self, uid: int, chat: int, cmd: str, args: list[str]) -> str:
        from . import busca, dispositivos
        s = busca.sessao(self.cfg, args[0], uid) if args else None
        if s is None:
            return "Essa lista é de uma busca antiga ou vencida (30 min). Mande o nome do jogo de novo."
        sid = args[0]
        if cmd == "/bp":
            n = int(args[1]) if len(args) > 1 and args[1].isdigit() else 0
            txt, self.next_buttons = busca.pagina(s, sid, n, rotulo)
            return txt
        if cmd == "/bf":
            alvo = args[1] if len(args) > 1 else "todas"
            if alvo != "todas":
                # "Só PSP" = pesquisar de novo NA plataforma: a fonte devolve os jogos dela que a 1ª lista (os mais
                # baixados de todas as plataformas) não trouxe. Teste real 28/11/2026: Ghost of Sparta não aparecia.
                if not re.fullmatch(r"[a-z0-9]{1,10}", alvo):
                    return "Plataforma inválida."
                return self._iniciar_busca(uid, f"{s['consulta']['termos']} {alvo}", chat)
            s["filtro"] = None
            self.save_cfg()
            txt, self.next_buttons = busca.pagina(s, sid, 0, rotulo)
            return txt
        r = busca.item(s, args[1]) if len(args) > 1 else None
        if r is None:
            return "Esse resultado não existe nesta busca. Abra a lista de novo."
        if cmd == "/bi":
            return self._detalhe_busca(sid, r)
        destino = args[2] if len(args) > 2 else "deck"
        if destino not in dispositivos.DISPOSITIVOS:
            return "Dispositivo desconhecido."
        if busca.eh_pacote(r) and (len(args) < 4 or args[3] != "pacote"):
            # teste real 28/11/2026: 'Pokemon Nintendo Switch ROMS' (44,9 GB, vários jogos) baixou com um toque
            self.next_buttons = [(f"📦 Baixar o pacote ({busca.tamanho_txt(r.get('tamanho'))})",
                                  f"/bd {sid} {r['rid']} {destino} pacote"), ("◀ Voltar à lista", f"/bp {sid} 0")]
            return (f"📦 «{r['titulo']}» é um PACOTE com vários jogos ({busca.tamanho_txt(r.get('tamanho'))}), não um "
                    "jogo só. Baixa tudo de uma vez e ocupa bastante espaço. Confirme se é isso mesmo que você quer.")
        return self._baixar_resultado(uid, chat, r, destino)

    def _detalhe_busca(self, sid: str, r: dict) -> str:
        from . import busca, dispositivos, transferir
        linhas = [f"🎮 {r['titulo']}",
                  f"Plataforma: {rotulo(r['console']) if r.get('console') else 'não identificada'}"]
        for rot, chave in (("Região", "regiao"), ("Formato", "formato"), ("Ano", "ano")):
            if r.get(chave):
                linhas.append(f"{rot}: {r[chave]}")
        if r["fonte"] != "biblioteca":
            linhas.append(f"Tamanho: {busca.tamanho_txt(r.get('tamanho'))}")
        linhas.append(f"Fonte: {busca.NOME_FONTE[r['fonte']]}" + (f" ({r['indexador']})" if r.get("indexador") else "")
                      + (f" · {r['seeders']} seeders" if r.get("seeders") else ""))
        if r.get("licenca"):
            linhas.append(f"Licença: {r['licenca']}"
                          + ("" if r.get("licenca_verificada") else " (declarada por quem enviou, não verificada)"))
        if r.get("ptbr"):
            linhas.append("PT-BR: indicado no nome do arquivo")
        else:
            linhas.append("PT-BR: depois de instalar procuro tradução da comunidade primeiro; sem ela, ofereço a IA "
                          "se o formato do jogo for suportado")
        na_bib = [g for g, e in transferir.carregar_mapa().items()
                  if e.get("console") == r.get("console")
                  and busca.normalizar(e.get("title", "")) == busca.normalizar(r["titulo"])]
        if r["fonte"] == "biblioteca" or na_bib:
            linhas.append("✅ Já está na sua biblioteca do Deck")
        linhas.append("")
        for d, info in dispositivos.DISPOSITIVOS.items():
            nivel, por = dispositivos.compatibilidade(d, r.get("console"))
            linhas.append(f"{dispositivos.SIMBOLO[nivel]} {info['nome']}: {por}"
                          + ("" if info["envio"] else " — envio direto ainda não ligado a este bot"))
        if r.get("origem"):
            linhas.append(r["origem"])
        botoes = []
        if r["fonte"] != "biblioteca" and not na_bib:
            botoes = self._botoes_destinos(sid, r)
        botoes.append(("◀ Voltar à lista", f"/bp {sid} 0"))
        self.next_buttons = botoes
        return "\n".join(linhas)

    # -- destinos múltiplos (2.0 Mobile §13): marca os aparelhos e baixa só neles --------------------------------------
    DESTINOS = (("deck", "Steam Deck"), ("rg505", "RG505"), ("poco", "Celular"))

    def _destinos_marcados(self, sid: str, rid: str) -> list[str]:
        return self.cfg.setdefault("destinos_sel", {}).get(f"{sid}:{rid}", ["deck"])

    def _botoes_destinos(self, sid: str, r: dict) -> list:
        from . import universal
        marcados = self._destinos_marcados(sid, r["rid"])
        conhecidos = {d["id"] for d in universal.dispositivos(self.paths)}
        from . import dispositivos
        botoes = []
        for d, nome in self.DESTINOS:
            if d == "poco" and d not in conhecidos:
                continue  # celular ainda não pareado: nem aparece
            console = {"mastersystem": "sms", "3ds": "n3ds"}.get(r.get("console"), r.get("console"))
            if (d == "deck" and dispositivos.compatibilidade("deck", console)[0] == "nao") or                     (d == "rg505" and console in universal.IMPOSSIVEL_RG505) or console == "switch2":
                continue  # destino incompatível nem aparece (Mobile §13: não obrigar a escolher o que não roda)
            botoes.append(((("☑ " if d in marcados else "☐ ") + nome), f"/bt {r['rid']} {d} {sid}"))
        if botoes:
            botoes.append(("⬇️ Baixar nos marcados", f"/bm {sid} {r['rid']}"))
        botoes.append(("📚 Só no catálogo (não baixa)", f"/bc {sid} {r['rid']}"))
        return botoes

    def _comando_destinos(self, uid: int, chat: int, cmd: str, args: list[str]) -> str:
        from . import busca, universal
        if cmd == "/bt":  # /bt <rid> <destino> <sid>: marca/desmarca
            rid, d, sid = (args + ["", "", ""])[:3]
        else:
            sid, rid = (args + ["", ""])[:2]
        s = busca.sessao(self.cfg, sid, uid)
        r = busca.item(s, rid) if s is not None else None
        if r is None:
            return "Essa busca expirou. Mande o nome do jogo de novo."
        sel = self.cfg.setdefault("destinos_sel", {})
        chave = f"{sid}:{rid}"
        if cmd == "/bt":
            atual = list(sel.get(chave, ["deck"]))
            atual = [x for x in atual if x != d] if d in atual else atual + [d]
            sel[chave] = atual
            self.save_cfg()
            texto = self._detalhe_busca(sid, r)
            return texto
        if cmd == "/bc":
            return universal.so_catalogo(self.paths, r["titulo"], r.get("console"))
        marcados = sel.get(chave, ["deck"])
        if not marcados:
            return "Nenhum aparelho marcado. Marque pelo menos um, ou use Só no catálogo."
        partes = []
        if "poco" in marcados:
            partes.append("Celular: instalar direto no celular ainda não existe; o jogo fica no catálogo do app.")
        outros = [d for d in marcados if d in ("rg505",)]
        if outros and "deck" not in marcados:
            return ("Por enquanto o arquivo chega ao RG505 passando pelo Deck: marque também o Steam Deck "
                    "(depois você pode liberar o espaço no Deck).")
        if "deck" in marcados:
            partes.insert(0, self._baixar_resultado(uid, chat, r, "deck"))
            if outros:
                universal.encaminhar_depois(self.paths, r["titulo"], r.get("console"), outros)
                partes.append("RG505: quando o download terminar e entrar na biblioteca, o PC copia para o RG505 e eu aviso.")
        return "\n".join(partes)

    def _checar_espaco(self, r: dict) -> tuple[bool, str]:
        from . import armazenamento
        try:
            livre, total = armazenamento.livre_em(Path(syncer._cfg(self.paths)["downloads_root"]))
            try:
                reserva = armazenamento.reservado(self.qbt.torrents())
            except Exception:  # noqa: BLE001 - qBittorrent fora do ar: conta sem reserva
                reserva = 0
            return armazenamento.checar(r.get("tamanho"), r.get("titulo", ""), livre, reserva, total)
        except Exception as e:  # noqa: BLE001 - conta de espaço nunca impede o download por erro dela mesma
            self.log(f"conta de espaço falhou: {type(e).__name__}: {e}")
            return True, ""

    def _baixar_resultado(self, uid: int, chat: int, r: dict, destino: str) -> str:
        """Um toque = no máximo um pedido: o mesmo resultado no mesmo destino não é pedido de novo."""
        from . import dispositivos
        if ops.in_safe_mode(self.paths):
            return "Safe-mode ativo; nenhum download foi iniciado."
        nivel, por = dispositivos.compatibilidade(destino, r.get("console"))
        if nivel == "nao" or not dispositivos.DISPOSITIVOS[destino]["envio"]:
            return f"Não baixei: {dispositivos.DISPOSITIVOS[destino]['nome']} — {por}."
        chave = f"{r['rid']}:{destino}"
        feitos = self.cfg.setdefault("aquisicoes", {})
        for k in [k for k, v in feitos.items() if time.time() - v.get("at", 0) > 7 * 86400]:
            feitos.pop(k)
        if chave in feitos:
            return f"Esse já foi pedido: {feitos[chave]['resposta']}"
        acao, console = r["acao"], r.get("console")
        if acao["tipo"] == "biblioteca":
            return "Esse já está na sua biblioteca."
        aviso_espaco = ""
        if destino == "deck":  # Smart Storage (2.0 §15): conta o espaço antes de pedir o download
            ok, aviso_espaco = self._checar_espaco(r)
            if not ok:
                return aviso_espaco
        if acao["tipo"] == "catalogo":
            resposta = self._agendar_catalogo(uid, chat, acao["item"])
        elif acao["tipo"] == "magnet":
            resposta = self.handle(uid, chat, f"/add {console} {acao['magnet']}" if console else f"/add {acao['magnet']}")
        elif acao["tipo"] == "prowlarr":
            resposta = self._adicionar_torrent_prowlarr(acao.get("download_url", ""), r["titulo"], console)
        elif acao["tipo"] == "ia_torrent":
            resposta = self._adicionar_torrent_ia(acao["id"], r["titulo"], console)
        elif acao["tipo"] in ("telegram", "copia"):
            from . import bibliotecas as B
            resposta = B.adquirir(self.paths, acao["oferta"], aviso=lambda t: self.send(chat, t) if chat else None)
        elif acao["tipo"] == "familia":
            from . import familia_servico
            try:
                resposta = familia_servico.puxar(self.paths, self.qbt, acao["gid"])
            except Exception as e:  # noqa: BLE001
                self.log(f"falha ao puxar da família: {type(e).__name__}")
                return "Não consegui puxar do Deck da família; confira a conexão com ele."
        else:
            return "Esse tipo de resultado ainda não sabe baixar."
        if resposta.startswith("Adicionado") and acao["tipo"] in ("prowlarr", "ia_torrent"):
            # a confirmação mostra o nome que a pessoa ESCOLHEU; o nome interno do torrent vai entre parênteses
            # (teste real 28/11/2026: escolheu 'Pokemon Nintendo Switch ROMS' e leu 'pokemon-shield_202604')
            quem = rotulo(console) if console else "plataforma a confirmar"
            interno = resposta.split(": ", 1)[1].split(". Aviso", 1)[0] if ": " in resposta else ""
            extra = f" (nome do arquivo: {interno})" if interno and busca_normal(interno) != busca_normal(r["titulo"]) else ""
            resposta = f"Adicionado ({quem}): {r['titulo']}{extra}. Aviso quando terminar." + self._power_note()
        if resposta.startswith(("Adicionado", "⬇️", "Esse download já está na fila")):
            feitos[chave] = {"at": time.time(), "resposta": resposta.split("\n")[0][:200]}
            self.save_cfg()
        if aviso_espaco:
            resposta = f"{resposta}\n{aviso_espaco}"
        return resposta

    def _adicionar_torrent_prowlarr(self, url: str, titulo: str, console: str | None) -> str:
        from . import prowlarr
        try:
            dados = prowlarr.baixar_torrent(self.paths, url)
        except prowlarr.BuscaErro:
            return "Não consegui pegar o torrent no Prowlarr. Tente de novo em instantes."
        return self._adicionar_torrent_bytes(dados, titulo, console)

    def _adicionar_torrent_ia(self, ident: str, titulo: str, console: str | None) -> str:
        from . import busca
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", ident or ""):
            return "Identificador inválido."
        url = f"https://archive.org/download/{ident}/{ident}_archive.torrent"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": busca.USER_AGENT})
            with urllib.request.urlopen(req, timeout=30) as resp:
                final = urllib.parse.urlsplit(resp.geturl())
                if final.scheme != "https" or not (final.hostname or "").endswith("archive.org"):
                    return "O torrent redirecionou para fora do Internet Archive; não baixei."
                dados = resp.read(5 * 1024 * 1024 + 1)
        except OSError:
            return "Não consegui pegar o torrent no Internet Archive. Tente de novo em instantes."
        if len(dados) > 5 * 1024 * 1024:
            return "Torrent grande demais; não baixei."
        return self._adicionar_torrent_bytes(dados, titulo, console)

    def _adicionar_torrent_bytes(self, dados: bytes, titulo: str, console: str | None) -> str:
        from . import dedup
        if not looks_like_torrent(dados):
            return "O arquivo recebido não é um torrent válido. Não baixei."
        nome = dedup.torrent_name(dados) or titulo
        if self._already(nome, console):
            return "Esse jogo já parece estar na biblioteca ou na fila; não baixei outra cópia."
        cat = console or "auto"
        try:
            self.qbt.add_file(dados, "resultado.torrent", cat, str(Path(syncer._cfg(self.paths)["downloads_root"]) / cat))
        except QbtError as e:
            return f"❌ Não consegui adicionar no qBittorrent: {e}"
        quem = rotulo(cat) if console else "plataforma a confirmar"
        return f"Adicionado ({quem}): {nome[:80]}. Aviso quando terminar." + self._power_note()


    def _iniciar_catalogo(self, uid: int, titulo: str, chat: int | None = None) -> str:
        """Guarda um único pedido curto e pede a plataforma, sem iniciar download."""
        titulo = " ".join((titulo or "").split())[:120]
        titulo = re.sub(r"^(?:baixa|baixar|download|instala|instalar|quero jogar)\s+", "", titulo, flags=re.I)
        titulo = re.sub(r"\s+(?:pra|para) mim$", "", titulo, flags=re.I).strip()
        if not titulo:
            return "Diga o nome do jogo primeiro."
        self.cfg.setdefault("catalogo", {})[str(uid)] = {
            "titulo": titulo, "at": time.time(), "id": pysecrets.token_hex(8), "chat": chat}
        self.save_cfg()
        from . import catalogo_downloads
        diretos = catalogo_downloads.pesquisar(self.paths, titulo)
        if len(diretos) == 1 and chat is not None:
            return self._agendar_catalogo(uid, chat, diretos[0])
        self.next_buttons = [("PC", "PC"), ("Switch", "Switch"), ("PS2", "PS2"), ("Wii", "Wii"),
                             ("GameCube", "GameCube"), ("PS1", "PS1"), ("NES", "NES"), ("SNES", "SNES"),
                             ("GBA", "GBA")]
        if diretos:
            consoles = sorted({item["console"] for item in diretos})
            self.next_buttons = [(rotulo(c), rotulo(c)) for c in consoles]
        return (f"«{titulo}»: em qual plataforma você quer jogar?\n"
                "Responda, por exemplo: PC, Switch, PS2, Wii, GameCube, PS1, PSP ou Xbox.\n\n"
                "Vou buscar nas fontes configuradas e iniciar o download da versão identificada.")

    def _agendar_catalogo(self, uid: int, chat: int, item: dict) -> str:
        from . import catalogo_downloads
        if ops.in_safe_mode(self.paths):
            return "Safe-mode ativo; nenhum download foi iniciado."
        op = catalogo_downloads.agendar(self.paths, self.store, item, chat=chat)
        self.cfg["catalogo"].pop(str(uid), None)
        self.save_cfg()
        return f"⬇️ {item['titulo']} ({rotulo(item['console'])}) entrou na fila {op}. Aviso quando estiver instalado."

    def _pesquisar_catalogo(self, uid: int, pedido: dict) -> str:
        from . import prowlarr
        anterior = self.searches.get(uid)
        if anterior and not anterior[1].done():
            return f"A pesquisa de «{pedido['titulo']}» está em andamento."
        future = self.search_pool.submit(prowlarr.pesquisar, self.paths, pedido["titulo"])
        self.searches[uid] = (dict(pedido), future)
        return f"Pesquisando «{pedido['titulo']}» ({rotulo(pedido['console'])}). Aviso quando iniciar o download."

    def notify_searches(self) -> None:
        from . import prowlarr
        for uid, (pedido, future) in list(self.searches.items()):
            if not future.done():
                continue
            self.searches.pop(uid)
            atual = self.cfg.get("catalogo", {}).get(str(uid), {})
            if (atual.get("id"), atual.get("console")) != (pedido.get("id"), pedido.get("console")):
                if atual.get("console") and atual.get("status") == "waiting_source":
                    self._pesquisar_catalogo(uid, atual)
                continue
            try:
                resultados = future.result()
            except prowlarr.BuscaErro:
                resultados = None
            resposta = self._receber_resultados(uid, pedido, resultados or [])
            # Um pedido indisponível é avisado uma vez. As retomadas seguem em silêncio.
            if atual.get("last_notice") != resposta:
                self.send(pedido["chat"], resposta)
                atual["last_notice"] = resposta
                self.save_cfg()

    def _receber_resultados(self, uid: int, pedido: dict, resultados: list[dict]) -> str:
        console, chat = pedido["console"], pedido["chat"]
        resultados = [j for j in resultados if parse_console(j["titulo"]) == console
                      and (valid_magnet(j.get("magnet", "")) or j.get("download_url"))]
        if not resultados:
            return (f"«{pedido['titulo']}» ({rotulo(console)}) está aguardando uma fonte de download. "
                    "Vou pesquisar novamente automaticamente. /buscar_novamente repete a busca agora.")
        automatico = self._resultado_automatico(pedido["titulo"], console, resultados)
        resultados = [resultados[automatico]] if automatico is not None else resultados[:8]
        self.cfg.setdefault("resultados_busca", {})[str(uid)] = {
            "console": console, "itens": resultados, "at": time.time()}
        self.save_cfg()
        if automatico is not None:
            resposta = self.handle(uid, chat, "/resultado 1")
            if resposta.startswith("Adicionado"):
                self.cfg["catalogo"].pop(str(uid), None)
                self.save_cfg()
            return f"{resultados[0]['titulo']}\n{resposta}"
        self.cfg["catalogo"].pop(str(uid), None)
        self.save_cfg()
        self.next_buttons = [(f"{i+1}. {j['titulo'][:45]}", f"/resultado {i+1}")
                             for i, j in enumerate(resultados)]
        return "Escolha o título para iniciar o download:\n" + "\n".join(
            f"{i+1}. {j['titulo']} — /resultado {i+1}" for i, j in enumerate(resultados))

    def notify_catalog_downloads(self) -> None:
        vistos = self.cfg.setdefault("catalog_notified", [])
        for op in reversed(self.store.list(states=("done", "failed", "pending"), limit=100)):
            if op.type != "catalog-download" or not op.params.get("chat"):
                continue
            result = json.loads(op.result) if op.result else {}
            fase = result.get("phase", op.state)
            marca = f"{op.id}:{fase}"
            if marca in vistos or (op.state == "pending" and not result.get("message")):
                continue
            mensagem = result.get("message") or ("Falha na aquisição. Consulte /queue." if op.state == "failed" else "")
            if mensagem:
                self.send(op.params["chat"], f"{op.params['item']['titulo']}\n{mensagem}")
                vistos.append(marca)
                self.cfg["catalog_notified"] = vistos[-500:]
                self.save_cfg()

    @staticmethod
    def _resultado_automatico(titulo: str, console: str, resultados: list[dict]) -> int | None:
        """Seleciona uma identidade exata, com desempate estável entre fontes equivalentes."""
        from . import dedup
        def chave(nome):
            for rx, plataforma in ALIASES:
                if plataforma == console:
                    nome = re.sub(rf"(?i)(?<!\w)(?:{rx})(?!\w)", " ", nome)
            return dedup.match_key(nome, console)
        procurado = chave(titulo)
        indices = [i for i, item in enumerate(resultados)
                   if chave(item["titulo"]) == procurado
                   and not re.search(r"(?i)\b(update|dlc|demo|beta|prototype)\b", item["titulo"])]
        if not indices:
            return None
        def prioridade(i):
            try:
                fontes = int(resultados[i].get("seeders") or 0)
            except (ValueError, TypeError):
                fontes = 0
            return (-fontes, resultados[i]["titulo"].casefold(), resultados[i].get("magnet", ""),
                    resultados[i].get("download_url", ""))
        return min(indices, key=prioridade)

    def retry_catalog_requests(self) -> None:
        """Retoma pedidos persistidos quando a fonte estava indisponível."""
        from . import busca
        vigias = self.cfg.get("vigias", {})
        for chave, v in list(vigias.items()):
            if time.time() - v.get("at", 0) > 30 * 86400 or v.get("uid") not in self.cfg["allowed"]:
                vigias.pop(chave)
                self.save_cfg()
                continue
            if time.time() < v.get("proxima", 0) or v["uid"] in self.buscas:
                continue
            v["proxima"] = time.time() + 6 * 3600
            self.save_cfg()
            self.buscas[v["uid"]] = {"texto": v["texto"], "chat": v["chat"], "vigia": True,
                                     "future": self.search_pool.submit(busca.pesquisar, self.paths, v["texto"])}
        for uid, pedido in list(self.cfg.get("catalogo", {}).items()):
            if (pedido.get("status") != "waiting_source" or not pedido.get("chat")
                    or time.time() < pedido.get("next_retry_at", 0) or int(uid) not in self.cfg["allowed"]):
                continue
            resposta = self.handle_message({"from": {"id": int(uid)}, "chat": {"id": pedido["chat"]},
                                            "text": rotulo(pedido["console"])})
            if str(uid) not in self.cfg.get("catalogo", {}) and resposta:
                self.send(pedido["chat"], resposta)

    def _downloading(self, magnet: str) -> str | None:
        """Nome do torrent se esse magnet já estiver no qBittorrent (mesmo código btih)."""
        import base64
        m = re.search(r"(?i)btih:([0-9a-f]{40}|[a-z2-7]{32})", magnet)
        if not m:
            return None
        h = m.group(1).lower()
        if len(h) == 32:
            h = base64.b32decode(h.upper()).hex()
        try:
            return next((t.get("name") or h[:8] for t in self.qbt.torrents() if (t.get("hash") or "").lower() == h), None)
        except Exception:  # noqa: BLE001 — qBittorrent fora do ar: segue o fluxo normal (o add avisa)
            return None

    # -- energia ------------------------------------------------------------------
    def _power_state(self) -> dict:
        try:
            return json.loads((self.paths.state / "power-state.json").read_text("utf-8"))
        except (OSError, ValueError):
            return {}

    def _power_note(self) -> str:
        st = self._power_state()
        if st.get("state") != "PAUSE":
            return ""
        return (f"\n🔌 Por enquanto o download fica pausado: {st.get('why', 'energia')}. "
                "Ele começa sozinho quando o Deck for para a tomada (ou mande /bateria sim).")

    def _battery(self, args) -> str:
        p = self.paths.config / "power.json"
        try:
            cfg = json.loads(p.read_text("utf-8")) if p.exists() else {}
        except (OSError, ValueError):
            cfg = {}
        if args and args[0].lower() in ("sim", "s", "on", "liga"):
            cfg["allow_on_battery"] = True
        elif args and args[0].lower() in ("nao", "não", "n", "off", "desliga"):
            cfg["allow_on_battery"] = False
        else:
            st = self._power_state()
            bat = f"{st['battery']}%" if st.get("battery") is not None else "?"
            return (f"Bateria: {bat} · downloads: {'pausados' if st.get('state') == 'PAUSE' else 'rodando'}"
                    f" ({st.get('why', '?')})\nFora da tomada: {'baixa' if cfg.get('allow_on_battery') else 'não baixa'}"
                    f" (abaixo de {cfg.get('min_battery_pct', 30)}% sempre pausa). Mude com /bateria sim ou /bateria nao")
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name("power.json.tmp")
        tmp.write_text(json.dumps(cfg, indent=1), "utf-8")
        tmp.replace(p)
        return ("✅ Agora baixa também na bateria (pausa abaixo de "
                f"{cfg.get('min_battery_pct', 30)}%). Vale em até 1 min." if cfg["allow_on_battery"]
                else "✅ Agora só baixa na tomada. Vale em até 1 min.")

    # -- duplicatas / remoção / qualidade ---------------------------------------
    def _map(self) -> dict:
        from . import remove
        try:
            return remove.effective_map(self.paths)
        except (OSError, ValueError):
            return {}

    def _corrigir_foto(self, foto: dict, legenda: str) -> str:
        """Foto/print de uma frase traduzida estranha + /corrigir [jogo] [| orientação]: troca só aquela frase."""
        from .traducao import comandos as trad
        from .traducao import corrigir_servico, ia
        try:
            info = self.call("getFile", file_id=foto["file_id"])
            with urllib.request.urlopen(f"https://api.telegram.org/file/bot{self.token}/{info['file_path']}",
                                        timeout=60) as r:
                img = r.read()
        except Exception as e:  # noqa: BLE001
            self.log(f"/corrigir: foto não baixou ({type(e).__name__})")
            return "❌ Não consegui pegar a foto do Telegram. Mande de novo daqui a pouco."
        res = corrigir_servico.corrigir(self.paths, ia.load_cfg(self.paths), img, legenda, self._map())
        if res.get("feito"):
            trad.traduzir(self, [res["gid"], "--forcar"])  # refaz o mod a partir do cache (rápido)
        return res["texto"]

    def _saves(self, args) -> str:
        from . import saves_sync, transferir
        from .remove import find
        if not args:
            pend = saves_sync.conflitos(self.paths)
            return ("Uso: /saves <jogo> — deixa os saves iguais no Deck e no PC (o mais novo vale).\n"
                    "/saves copias <jogo> — as 5 cópias automáticas (feitas antes de cada vez que o jogo abre).\n"
                    + ("Conflitos esperando você: " + ", ".join(pend) + " → /saves <jogo> deck  ou  /saves <jogo> pc"
                       if pend else "Nenhum conflito pendente."))
        if args[0].lower() == "auto":  # /saves auto [sim|nao]: sincronizar sozinho ao fechar o jogo
            flag = self.paths.config / "saves-auto-desligado"
            if args[1:2] and args[1].lower() in ("nao", "não"):
                flag.write_text("1")
            elif args[1:2] and args[1].lower() == "sim":
                flag.unlink(missing_ok=True)
            return ("💾 Saves automáticos: " + ("DESLIGADOS" if flag.exists() else "LIGADOS") + ". Ligados, ao fechar um jogo "
                    "que já foi sincronizado uma vez, os saves vão para a fila e o PC iguala quando estiver ligado "
                    "(só aviso se der conflito). /saves auto sim|nao")
        if args[0].lower() in ("continuo", "contínuo", "usar"):  # continuar o jogo em outro aparelho
            from . import saves_continuo
            if args[0].lower() == "usar":
                if len(args) < 3 or args[2].lower() not in ("deck", "rg505"):
                    return "Uso: /saves usar <save> deck|rg505 (os nomes aparecem em /saves continuo)"
                return saves_continuo.usar(self.paths, args[1], args[2].lower())
            return saves_continuo.texto(self.paths)
        if args[0].lower() == "rg505":  # histórico dos saves do RG505 (copiados pelo agente do PC)
            from . import saves_rg505
            return saves_rg505.texto()
        if args[0].lower() in ("copias", "cópias", "voltar", "proteger"):  # Time Machine: cópias antes de cada sessão
            return self._copias_saves(args)
        lado = args[-1].lower() if args[-1].lower() in ("deck", "pc") else None
        q = " ".join(args[:-1] if lado else args)
        lm = self._map()
        hits = find(lm, q)
        if len(hits) != 1:
            return "Não achei um só jogo com esse nome." if not hits else "Achei mais de um: seja mais específico."
        gid = hits[0]
        msg = (saves_sync.escolher(self.paths, gid, lado) + " ") if lado else ""
        transferir.enfileirar(gid, lm[gid].get("title", gid), direcao="saves")
        return f"💾 {msg}Sincronização dos saves de {lm[gid].get('title', gid)} na fila: o PC faz em até 5 min e eu aviso."

    def _copias_saves(self, args: list[str]) -> str:
        """/saves copias <jogo>  ·  /saves voltar <jogo> <n> — o estado atual vira cópia antes de voltar."""
        from . import copia_saves as C
        from .remove import find
        n = int(args[-1]) if args[0].lower() in ("voltar", "proteger") and len(args) > 2 and args[-1].isdigit() else None
        q = " ".join(args[1:-1] if n else args[1:])
        lm = self._map()
        hits = find(lm, q) if q else []
        if len(hits) != 1:
            return ("Uso: /saves copias <jogo>  ·  /saves voltar <jogo> <número>" if not q else
                    "Não achei um só jogo com esse nome." if not hits else "Achei mais de um: seja mais específico.")
        gid, titulo = hits[0], lm[hits[0]].get("title", hits[0])
        if n is None:
            cs = C.copias(self.paths, gid)
            if not cs:
                return f"💾 {titulo}: nenhuma cópia ainda (ela é feita sozinha toda vez que o jogo abre)."
            self.next_buttons = [(f"↩ Voltar a {i}", f"/saves voltar {q} {i}") for i in range(1, min(len(cs), 3) + 1)]
            return (f"💾 Cópias dos saves de {titulo} (1 = a mais nova, feita antes da última vez que você jogou):\n"
                    + "\n".join(f"{i}. {c.name.replace('_', ' ')} UTC" + (" 🔒" if C.protegida(c) else "")
                                for i, c in enumerate(cs, 1))
                    + f"\nPara voltar: /saves voltar {q} <número> (feche o jogo antes; o save de agora vira cópia)."
                    + "\nGuardo as 5 mais novas, 1 por dia na última semana e 1 por semana por 8 semanas."
                    + f" /saves proteger {q} <número> guarda uma para sempre.")
        if args[0].lower() == "proteger":
            try:
                return "💾 " + C.proteger(self.paths, gid, n) + f" — {titulo}."
            except ValueError as e:
                return f"💾 {e}"
        from .ops import game_running
        if game_running():
            return "Feche o jogo antes de voltar um save (o emulador regravaria por cima)."
        try:
            return "💾 " + C.voltar(self.paths, gid, n) + f" — {titulo}."
        except ValueError as e:
            return f"💾 {e}"

    def _guardar_playlist(self, nome: str, link: str) -> str:
        from . import painel
        from .painel import Erro
        p = painel.Ponte(self.paths, self.qbt, self.store)
        nome = " ".join(nome.replace("/playlist", " ").split())
        if not nome:
            nome = f"Playlist {len(painel.musica(p, {})['playlists']) + 1}"
        try:
            painel.musica_salvar(p, {"nome": nome, "uri": link})
        except Erro as e:
            return f"🎵 {e}"
        self.next_buttons = [("▶ Tocar agora", f"/musica {nome}")]
        return f"🎵 Playlist guardada como \"{nome}\". Toque com /musica {nome} ou no painel (Música)."

    def _musica(self, args) -> str:
        """/musica (o que toca) · /musica pausar|tocar|proxima|anterior · /musica <playlist guardada no painel>."""
        from . import painel
        from .painel import Erro
        p = painel.Ponte(self.paths, self.qbt, self.store)
        acoes = {"pausar": "pausar", "pause": "pausar", "tocar": "tocar", "play": "tocar", "proxima": "proxima",
                 "próxima": "proxima", "anterior": "anterior", "voltar": "anterior"}
        try:
            if not args:
                d = painel.musica(p, {})
                t = d["tocando"]
                lst = ", ".join(x["nome"] for x in (d["playlists"] + d.get("minhas", []))[:25]) or                     "nenhuma (painel do Deck → Música → Conectar Spotify)"
                return ((f"🎵 {t['titulo']} — {t['artista']} ({t['estado']})" if t and t.get("titulo")
                         else "🎵 Nada tocando agora.") + f"\nPlaylists: {lst}\nUso: /musica <playlist> | pausar | proxima")
            q = " ".join(args).strip().lower()
            if q == "conectar":  # Spotify do Deck sem o app: instala o player e manda o link de login
                return "🎵 " + painel.musica_conectar(p, {})["texto"]
            if q in acoes:
                painel.musica_midia(p, {"acao": acoes[q]})
                return "🎵 ok"
            d = painel.musica(p, {})
            todas = d["playlists"] + d.get("minhas", [])  # guardadas + as da sua conta (Música → Conectar Spotify)
            pl = next((x for x in todas if x["nome"].lower() == q), None) or next(
                (x for x in todas if q in x["nome"].lower()), None)
            if not pl:
                return "Não achei essa playlist. Guarde-a no painel do Deck (Música) ou mande /musica para ver a lista."
            return "🎵 " + painel.musica_playlist(p, pl)["texto"]
        except Erro as e:
            return f"🎵 {e}"

    def _bring_back(self, args) -> str:
        from . import remove
        gone = remove.removed_games(self.paths)
        if not args:
            if not gone:
                return "Nenhum jogo removido que ainda tenha os arquivos no lugar."
            return "Removidos (arquivos ainda no Deck):\n" + "\n".join(f"• {e['title']}" for e in gone.values()) + \
                "\n\nPara trazer de volta: /devolver <nome>"
        hits = remove.find(gone, " ".join(args), include_removed=True)
        if len(hits) != 1:
            return ("Achei mais de um:\n" + "\n".join(f"• {gone[g]['title']}" for g in hits[:10])) if hits else \
                "Não achei esse jogo entre os removidos (/devolver mostra a lista)."
        title = remove.bring_back(self.paths, hits[0])
        res = syncer.run_sync(self.paths, self.store, self.qbt, explicit=self.cfg.get("explicit"))
        return f"↩️ {title} voltando para a biblioteca.\n{res}"

    def _already(self, name, console):
        if not name:
            return None
        from . import dedup
        try:
            ts = self.qbt.torrents()
        except QbtError:
            ts = []
        return dedup.find_existing(name, console, self._map(), ts)

    def _release_held(self) -> str:
        h = self.cfg.pop("held", None)
        self.save_cfg()
        if not h or time.time() - h.get("at", 0) > 3600:
            return "Nada guardado para baixar (vale por 1 hora depois do aviso)."
        dest = str(Path(syncer._cfg(self.paths)["downloads_root"]) / h["cat"])
        try:
            from .qbt import DUP_OK_TAG
            if h.get("magnet"):
                self.qbt.add(h["magnet"], h["cat"], dest, extra_tags=DUP_OK_TAG)
            else:
                self.qbt.add_file(Path(h["file"]).read_bytes(), h["fname"], h["cat"], dest, extra_tags=DUP_OK_TAG)
                Path(h["file"]).unlink(missing_ok=True)
        except (QbtError, OSError) as e:
            return f"❌ {e}"
        return f"⬇️ Baixando {h.get('name') or 'download'} mesmo assim. Aviso quando terminar." + self._power_note()

    def _duplicates(self) -> str:
        from . import dedup, remove
        lm = self._map()
        entries, lines = [], []
        for grp in dedup.library_dups(lm):
            lines.append("Mesmo jogo:")
            for g in grp:
                entries.append({"gid": g})
                try:
                    size = remove.plan(self.paths, g, syncer.rom_roots()).size
                except (KeyError, OSError):
                    size = 0
                where = "cartão SD" if str(lm[g]["rom"]).startswith("/run/media/") else "memória interna"
                lines.append(f"  {len(entries)}. {lm[g]['title']} — {size / 1e9:.1f} GB · {where}")
        st = syncer._state(self.paths)
        try:
            live = {t["hash"]: t for t in self.qbt.torrents()}
        except QbtError:
            live = {}
        extra = [(h, v) for h, v in st.get("ingested", {}).items()
                 if v.get("duplicate_of") and h in live and not v.get("removed")]
        if extra:
            lines.append("Downloads repetidos que ainda ocupam espaço:")
            for h, v in extra:
                entries.append({"hash": h, "name": v["name"]})
                lines.append(f"  {len(entries)}. {v['name']} — {live[h].get('size', 0) / 1e9:.1f} GB (cópia de «{v['duplicate_of']}»)")
        self.cfg["listing"] = entries
        self.save_cfg()
        if not entries:
            return "Nenhum jogo repetido 👍"
        return "\n".join(lines) + "\n\nPara tirar um: /remover <nº>  (mostra o que vai acontecer e pede confirmação)"

    def _remove(self, args) -> str:
        from . import remove
        if not args:
            return "Uso: /remover <nº do /duplicados ou nome do jogo>"
        confirm = args[-1].lower() in ("confirmar", "sim")
        q = args[:-1] if confirm else args
        lm = self._map()
        listing = self.cfg.get("listing") or []
        if len(q) == 1 and q[0].isdigit() and 0 < int(q[0]) <= len(listing):
            e = listing[int(q[0]) - 1]
            if "hash" in e:
                if not confirm:
                    return f"Apagar o download repetido «{e['name']}» (o jogo original fica)?\nConfirme: /remover {q[0]} confirmar"
                try:
                    self.qbt.delete(e["hash"], delete_files=True)
                except QbtError as ex:
                    return f"❌ {ex}"
                st = syncer._state(self.paths)
                st.get("ingested", {}).get(e["hash"], {})["removed"] = True
                syncer._save_state(self.paths, st)
                return "🗑️ Download repetido removido. A cópia na quarentena some de vez com /quarantine clear <id>."
            hits = [e["gid"]]
        else:
            hits = remove.find(lm, " ".join(q))
        if not hits:
            return "Não achei esse jogo. Veja os números em /duplicados."
        if len(hits) > 1:
            return "Achei mais de um, seja mais específico:\n" + "\n".join(
                f"• {lm[g]['title']} ({lm[g]['console']})" for g in hits[:10])
        if ops.game_running():
            return "Feche o jogo antes de remover."
        try:
            rp = remove.plan(self.paths, hits[0], syncer.rom_roots())
        except KeyError as ex:
            return str(ex)
        if not confirm:
            return rp.describe() + f"\n\nConfirme: /remover {' '.join(q)} confirmar"
        out = remove.apply(self.paths, self.store, rp, self.qbt)
        self.cfg.pop("listing", None)
        self.save_cfg()
        return "🗑️ Removido: " + rp.title + "\n" + "\n".join("• " + x for x in out)

    def _quality(self, args) -> str:
        from . import quality, remove
        lm = self._map()
        if not args or args[0] == "lista":
            ls = quality.listing(self.paths, lm)
            return ("Jogos com qualidade própria:\n" + "\n".join(ls)) if ls else \
                "Nenhum jogo com qualidade própria — todos usam o padrão do console.\nUso: /qualidade <jogo> nativo|2x|3x|padrão"
        if len(args) < 2:
            return "Uso: /qualidade <jogo> nativo|2x|3x|padrão"
        hits = remove.find(lm, " ".join(args[:-1]))
        if len(hits) != 1:
            return ("Achei mais de um:\n" + "\n".join(f"• {lm[g]['title']}" for g in hits[:10])) if hits else "Não achei esse jogo."
        g = hits[0]
        try:
            return f"{lm[g]['title']}: " + quality.set_override(self.paths, g, lm[g]["console"], args[-1].lower())
        except ValueError as ex:
            return str(ex)

    def _escolher_console(self, uid: int, dito, interno: str | None):
        """Console do download: o que a pessoa disse JUNTO > o nome de dentro do torrent > o dito ANTES.
        Falha real 14/11/2026: "Ps1" (resposta sobre o download anterior) virou o console do próximo, e o
        "(PS2)DARKWATCH.7z" foi marcado como PS1. O nome de dentro do torrent agora vale mais que o dito antes."""
        from . import content
        pista = content.classify(interno) if interno else None
        if dito:
            if pista and pista != dito:
                return dito, f"\n⚠️ O download se chama «{interno}», que parece {rotulo(pista)}."
            return dito, ""
        antes = self._console_for(uid, None)
        if pista:
            if antes and antes != pista:
                return pista, (f"\n⚠️ Você tinha dito {rotulo(antes)}, mas o próprio download se chama «{interno}». "
                               f"Baixei como {rotulo(pista)}.")
            return pista, ""
        return antes, ""

    def _lembrar_sem_console(self, uid: int, h: str | None, nome: str) -> None:
        """Download sem console: o próximo nome de console que a pessoa mandar (em 10 min) vale para ELE."""
        if h:
            self.cfg.setdefault("sem_console", {})[str(uid)] = {"hash": h, "name": nome, "at": time.time()}

    def _console_do_ultimo(self, uid: int, c: str) -> str | None:
        s = self.cfg.get("sem_console", {}).get(str(uid))
        if not s or time.time() - s.get("at", 0) >= PENDING_TTL:
            return None
        self.cfg["sem_console"].pop(str(uid))
        self._definir_console(s["hash"], c)
        self.save_cfg()
        return (f"Ok, {s['name']} = {rotulo(c)}.\nPara escolher o console do próximo download, mande o nome dele de "
                "novo antes do link.")

    def _definir_console(self, h: str, c: str) -> None:
        """Vale no /sync (explicit) e no qBittorrent (categoria). Download pulado volta a ser tentado."""
        self.cfg.setdefault("explicit", {})[h] = c
        st = syncer._state(self.paths)
        if st.get("ingested", {}).get(h, {}).get("skipped"):
            st["ingested"].pop(h); syncer._save_state(self.paths, st)
        try:
            self.qbt.set_category(h, c)
        except Exception as e:  # noqa: BLE001 — o explicit já basta para o /sync
            self.log(f"categoria não trocada no qBittorrent ({type(e).__name__}); o /sync usa o console escolhido")

    def _console_for(self, uid: int, found):
        if found:
            return found
        p = self.cfg.get("pending_console", {}).get(str(uid))
        if p and time.time() - p["at"] < PENDING_TTL:
            return p["console"]
        return None

    def notify_finished(self) -> None:
        """Avisa uma vez quando cada download termina."""
        chat = self.cfg.get("notify_chat")
        if not chat:
            return
        from .qbt import DONE_STATES
        done = set(self.cfg.get("notified", []))
        try:
            ts = self.qbt.torrents()
        except QbtError:
            return
        new = [t for t in ts if t["state"] in DONE_STATES and t["hash"] not in done]
        if not new:
            self._retry_stuck(chat, ts)
            return
        names = ", ".join(t["name"] for t in new)
        # Decisão do usuário (2026-11-06): download concluído => /sync automático (substitui o /sync manual da v5.1)
        auto = syncer._cfg(self.paths).get("auto_sync", True)
        if auto and ops.game_running():
            if not self.cfg.get("waiting_game"):
                self.send(chat, f"✅ Download concluído: {names}\nVou colocar na biblioteca quando você fechar o jogo.")
                self.cfg["waiting_game"] = True; self.save_cfg()
            return  # tenta de novo no próximo ciclo
        self.cfg["waiting_game"] = False
        self.cfg["notified"] = sorted(done | {t["hash"] for t in new})[-500:]
        self.save_cfg()
        if not auto:
            self.send(chat, f"✅ Download concluído: {names}\nMande /sync para colocar na biblioteca.")
            return
        self.cfg["last_retry"] = time.time(); self.save_cfg()  # acabou de sincronizar: nova tentativa só em 1 h
        result = syncer.run_sync(self.paths, self.store, self.qbt, explicit=self.cfg.get("explicit"))
        self.send(chat, f"✅ Download concluído: {names}\n\n{result}")

    def notify_removidos(self) -> None:
        """Você tirou um jogo pelo próprio Steam ("Remover da biblioteca"): pergunta UMA vez se quer apagar os
        arquivos também (como o "Desinstalar" do Steam). Originais escondidos pela versão traduzida não entram."""
        from . import plugin_bridge, remove
        chat = self.cfg.get("notify_chat")
        done = json.loads(plugin_bridge.done_path(self.paths).read_text("utf-8")) \
            if plugin_bridge.done_path(self.paths).exists() else {}
        tirados = {g for g, e in remove.removed_games(self.paths).items()
                   if not (done.get(g) or {}).get("motivo") and e.get("console") != "pc"}
        if "removidos_avisados" not in self.cfg:  # 1ª vez: o que já estava tirado não vira enxurrada de perguntas
            self.cfg["removidos_avisados"] = sorted(tirados)
            self.save_cfg()
            return
        try:  # já perguntado na tela do Deck (painel): não pergunta de novo pelo Telegram
            from .painel import perguntados_path
            na_tela = set(json.loads(perguntados_path(self.paths).read_text("utf-8")))
        except (OSError, ValueError, ImportError):
            na_tela = set()
        novos = sorted(tirados - set(self.cfg["removidos_avisados"]) - na_tela)
        if not novos or not chat:
            return
        lm = remove.effective_map(self.paths)
        for g in novos:
            t = lm.get(g, {}).get("title", g)
            self.send(chat, f"🗑️ Você tirou {t} da biblioteca do Steam. Os arquivos ainda estão no Deck ocupando espaço.\n"
                            "Quer apagar também? (vão para a quarentena por 30 dias, dá para desfazer)",
                      buttons=[("Apagar os arquivos", f"/remover {g} confirmar"), ("Trazer de volta", f"/devolver {g}")])
        self.cfg["removidos_avisados"] = sorted(set(self.cfg["removidos_avisados"]) | set(novos))
        self.save_cfg()

    def notify_stalled(self, now: float | None = None) -> None:
        """Avisa UMA vez por download: sem fontes há 30 min (ninguém compartilhando) ou parado com erro
        (disco cheio, cartão SD removido). O resto da fila segue andando (QUEUE_PREFS no qbt.py)."""
        chat = self.cfg.get("notify_chat")
        if not chat:
            return
        try:
            ts = self.qbt.torrents()
        except QbtError:
            return
        now = time.time() if now is None else now
        seen = self.cfg.setdefault("stalled_notified", {})
        msgs = []
        for t in ts:
            h, name = t.get("hash"), (t.get("name") or "download")[:60]
            if not h or seen.get(h):
                continue
            st = t.get("state", "")
            if st in ("error", "missingFiles"):
                msgs.append(f"❌ «{name}» parou com erro no qBittorrent: disco cheio ou cartão SD removido? "
                            "Libere espaço (/disk mostra os maiores) ou recoloque o cartão; depois mande /resume.")
                seen[h] = "erro"
            elif (st in ("metaDL", "stalledDL", "forcedMetaDL") and (t.get("progress") or 0) < 1
                  and now - (t.get("added_on") or now) > STALLED_AFTER and not t.get("num_seeds")):
                pct = (t.get("progress") or 0) * 100
                msgs.append(f"⚠️ «{name}» está há mais de {STALLED_AFTER // 60} min sem fontes "
                            f"(ninguém compartilhando; {pct:.0f}% baixado). Os outros downloads continuam normalmente. "
                            "Ele segue tentando sozinho; se não andar, procure outro torrent do mesmo jogo.")
                seen[h] = "sem-fontes"
        live = {t.get("hash") for t in ts}
        for h in [h for h in seen if h not in live]:  # download apagado: esquece
            seen.pop(h)
        if msgs:
            self.save_cfg()
            self.send(chat, "\n\n".join(msgs))

    def notify_performance(self) -> None:
        """Entrega uma vez o alerta de travamento detectado enquanto a partida ainda está aberta."""
        chat = self.cfg.get("notify_chat")
        if not chat:
            return
        from . import perf
        msg = perf.live_message(self.paths)
        if msg:
            self.send(chat, msg)

    def _retry_stuck(self, chat, ts) -> None:
        """Download concluído que não entrou na biblioteca (ex.: erro corrigido depois): tenta de novo
        a cada hora, em silêncio; avisa só se algum jogo entrar."""
        if not syncer._cfg(self.paths).get("auto_sync", True) or ops.game_running():
            return
        from .qbt import DONE_STATES
        st = syncer._state(self.paths)
        stuck = [t for t in ts if t["state"] in DONE_STATES and t["hash"] not in st.get("ingested", {})
                 and t["hash"] not in st.get("pending", {})]
        last = self.cfg.get("last_retry", 0)
        if not stuck or time.time() - last < 3600:
            return
        self.cfg["last_retry"] = time.time(); self.save_cfg()
        result = syncer.run_sync(self.paths, self.store, self.qbt, explicit=self.cfg.get("explicit"))
        if result.split(" ", 1)[0] not in ("0", "Feche", "Safe-mode", "Jogo"):
            self.send(chat, "🔁 Nova tentativa automática:\n" + result)

    def notify_safe_mode(self) -> None:
        """Safe-mode ligado sozinho (testes, /sync travando): avisa uma vez, com o motivo e a saída."""
        chat = self.cfg.get("notify_chat")
        flag = ops.safe_mode_flag(self.paths)
        cur = flag.read_text("utf-8").strip() if flag.exists() else ""
        if not chat or cur == self.cfg.get("safe_notified", ""):
            return
        self.cfg["safe_notified"] = cur
        self.save_cfg()
        if cur:
            reason = cur.split(" ", 1)[1] if " " in cur else cur
            self.send(chat, f"🛑 O Deck Commander entrou em modo de segurança: {reason}.\n"
                            "Downloads e automações pararam; nada foi apagado. O bot continua aqui.\n"
                            "Para voltar ao normal: /sos off  (veja antes com /diagnostico)")

    def _manutencao(self) -> None:
        """Avisos, nuvem, guardião, protetor… Roda numa thread própria (laco_manutencao): nada disso pode atrasar a
        resposta a um botão ou mensagem."""
        with self.trava:  # passos rápidos que mexem em self.cfg
            try:
                self.notify_safe_mode()
            except Exception as e:  # noqa: BLE001
                self.log(f"aviso de safe-mode: {e}")
            try:
                from .traducao import comandos as trad
                trad.notify(self)
                trad.progress_notify(self)
            except Exception as e:  # noqa: BLE001
                self.log(f"aviso de tradução: {e}")
            try:
                self.notify_finished()
            except Exception as e:  # noqa: BLE001
                self.log(f"aviso de download: {e}")
            try:
                self.retry_catalog_requests()
                self.notify_catalog_downloads()
            except Exception as e:  # noqa: BLE001 — falha de fonte preserva os pedidos
                self.log(f"retomada de busca: {type(e).__name__}")
            try:  # tradução da comunidade: achou, não existe ou precisa de você
                from .traducao import comunidade
                if self.cfg.get("notify_chat"):
                    for aviso in comunidade.avisos(self.paths):
                        self.send(self.cfg["notify_chat"], aviso)
            except Exception as e:  # noqa: BLE001
                self.log(f"aviso da comunidade: {e}")
            try:
                self.notify_stalled()
            except Exception as e:  # noqa: BLE001
                self.log(f"aviso de download parado: {e}")
            try:
                self.notify_performance()
            except Exception as e:  # noqa: BLE001
                self.log(f"aviso de desempenho: {e}")
            try:
                self.notify_native_engine()
            except Exception as e:  # noqa: BLE001
                self.log(f"aviso do Native Engine: {e}")
            try:
                from . import transferir
                transferir.notificar(self)
            except Exception as e:  # noqa: BLE001
                self.log(f"aviso de transferência: {e}")
            try:
                from . import familia_servico
                familia_servico.avisar_presenca(self)
            except Exception as e:  # noqa: BLE001
                self.log(f"família: {e}")
            try:
                from . import v08_comandos
                v08_comandos.avisar_convite(self)
            except Exception as e:  # noqa: BLE001
                self.log(f"netplay: {e}")
            try:
                from . import pkg_processor
                pkg_processor.notificar(self)
            except Exception as e:  # noqa: BLE001
                self.log(f"aviso de PKG: {e}")
            try:
                from . import fabrica_status
                fabrica_status.notificar(self)
            except Exception as e:  # noqa: BLE001
                self.log(f"aviso da fábrica: {e}")
            try:
                from . import app_android
                app_android.notificar(self)
            except Exception as e:  # noqa: BLE001
                self.log(f"app Android: {e}")
            try:
                self.notify_removidos()
            except Exception as e:  # noqa: BLE001
                self.log(f"aviso de jogo tirado do Steam: {e}")

    def _manutencao_longa(self) -> None:
        """Tarefas que podem levar minutos (protetor, guardião, nuvem): SEM a trava, para não segurar o bot."""
        if True:
            try:  # ports nativos: versão nova de algum port acompanhado (1x por dia)
                marca = self.paths.state / "ports-conferidos"
                if not marca.exists() or time.time() - marca.stat().st_mtime > 86400:
                    marca.write_text("ok")
                    from . import ports_nativos
                    cache = ports_nativos.releases(self.paths, ports_nativos.catalogo(self.paths))
                    for aviso in ports_nativos.novidades(self.paths, cache):
                        if self.cfg.get("notify_chat"):
                            self.send(self.cfg["notify_chat"], aviso)
            except Exception as e:  # noqa: BLE001
                self.log(f"ports nativos: {e}")
            try:  # radar de traduções: jogos ainda sem português voltam para a busca da comunidade a cada 30 dias
                from .traducao import comunidade as _com
                marca_r = self.paths.state / "radar-traducao-conferido"
                if not marca_r.exists() or time.time() - marca_r.stat().st_mtime > 86400:
                    marca_r.write_text("ok")
                    _com.radar(self.paths)
            except Exception as e:  # noqa: BLE001
                self.log(f"radar de traduções: {e}")
            try:  # radar de ports novos (1 consulta por dia no GitHub; só avisa projeto novo, nada instala)
                from . import ports_radar
                for aviso in ports_radar.rodar(self.paths):
                    if self.cfg.get("notify_chat"):
                        self.send(self.cfg["notify_chat"], aviso)
            except Exception as e:  # noqa: BLE001
                self.log(f"radar de ports: {e}")
            try:  # formato que o emulador lê (ex.: Switch 2 .nup -> dump do Lichii), a cada 10 min, sem jogo aberto
                marca_c = self.paths.state / "converter-rodou"
                if not marca_c.exists() or time.time() - marca_c.stat().st_mtime > 600:
                    marca_c.write_text("ok")
                    from . import converter
                    for aviso in converter.rodar(self.paths):
                        if self.cfg.get("notify_chat"):
                            self.send(self.cfg["notify_chat"], aviso)
            except Exception as e:  # noqa: BLE001
                self.log(f"conversão: {e}")
            try:  # Commander Play: gêneros do Wikidata da biblioteca, 6 jogos a cada 30 min (sem jogo aberto)
                marca_p = self.paths.state / "play-dna-rodou"
                if not marca_p.exists() or time.time() - marca_p.stat().st_mtime > 1800:
                    marca_p.write_text("ok")
                    from . import play
                    from .ops import game_running
                    if not game_running():
                        play.enriquecer(self.paths, n=6)
                        play.aquecer(self.paths)
            except Exception as e:  # noqa: BLE001
                self.log(f"Play DNA: {e}")
            try:  # equipe de QA: jornadas reais de usuário a cada 2 h, sem jogo aberto (só leitura)
                marca_q = self.paths.state / "qa-jornadas-rodou"
                if not marca_q.exists() or time.time() - marca_q.stat().st_mtime > 7200:
                    from .ops import game_running
                    if not game_running():
                        marca_q.write_text("ok")
                        from . import qa_jornadas
                        qa_jornadas.rodar(self.paths, avisar=(lambda t: self.send(self.cfg["notify_chat"], t))
                                          if self.cfg.get("notify_chat") else None)
            except Exception as e:  # noqa: BLE001
                self.log(f"QA jornadas: {e}")
            try:  # saves iguais entre Deck e RG505 (a cada 10 min; também roda ao fechar um jogo)
                marca_s = self.paths.state / "saves-continuo-rodou"
                if not marca_s.exists() or time.time() - marca_s.stat().st_mtime > 600:
                    marca_s.write_text("ok")
                    from . import saves_continuo
                    from . import saves_cartucho
                    for aviso in saves_continuo.sincronizar(self.paths) + saves_cartucho.sincronizar(self.paths):
                        if self.cfg.get("notify_chat"):
                            self.send(self.cfg["notify_chat"], aviso)
            except Exception as e:  # noqa: BLE001
                self.log(f"saves contínuos: {e}")
            try:  # lista de desejos: radar (2 jogos por vez, cada um 1x por dia)
                from . import busca, desejos
                for aviso in desejos.radar(self.paths, busca.pesquisar):
                    if self.cfg.get("notify_chat"):
                        self.send(self.cfg["notify_chat"], aviso)
            except Exception as e:  # noqa: BLE001
                self.log(f"desejos: {e}")
            try:  # ports instalados com versão nova: atualiza sozinho (na tomada, sem jogo aberto)
                from . import ports_atualizar
                from .power import read_power
                pend = [x for x in ports_atualizar.pendentes(self.paths)
                        if ports_atualizar.pode_tentar_sozinho(self.paths, x["id"], x["nova"])]
                if pend and not ops.game_running() and read_power().ac_online:
                    for x in pend:
                        msg = self._atualizar_port(x["id"], automatico=True)
                        if msg.startswith("⬆️") and self.cfg.get("notify_chat"):
                            self.send(self.cfg["notify_chat"], msg)
            except Exception as e:  # noqa: BLE001
                self.log(f"ports nativos: {e}")
            try:  # protetor de tela com a arte dos jogos: refeito 1x por dia (jogos novos, recentes primeiro)
                marca = self.paths.state / "protetor-montado"
                if not marca.exists() or time.time() - marca.stat().st_mtime > 86400:
                    from . import protetor
                    self.log(protetor.montar())
                    marca.write_text("ok")
            except Exception as e:  # noqa: BLE001
                self.log(f"protetor de tela: {e}")
            try:  # guardião: cópia diária das configurações dos emuladores; atualizou e quebrou → volta sozinho
                marca = self.paths.state / "guardiao-rodou"
                if not marca.exists() or time.time() - marca.stat().st_mtime > 3600:
                    marca.write_text("ok")
                    from . import guardiao
                    for aviso in guardiao.Guardiao(Path.home(), self.paths.data / "guardiao").rodada():
                        if self.cfg.get("notify_chat"):
                            self.send(self.cfg["notify_chat"], aviso)
            except Exception as e:  # noqa: BLE001
                self.log(f"guardião: {e}")
            try:  # saves na nuvem (Google Drive): de hora em hora, se o PC já ligou a conta
                marca = self.paths.state / "nuvem-rodou"
                if (self.paths.config / "rclone.conf").exists() and (
                        not marca.exists() or time.time() - marca.stat().st_mtime > 3600):
                    marca.write_text("ok")
                    from . import nuvem
                    n, _ = nuvem.do_deck()
                    for linha in n.sincronizar():
                        if linha.startswith("⚠️"):
                            self.log("nuvem: " + linha)
            except Exception as e:  # noqa: BLE001
                self.log(f"nuvem: {e}")

    def _laco_manutencao(self) -> None:
        while True:
            for passo in (self._manutencao, self._manutencao_longa):
                try:
                    passo()
                except Exception as e:  # noqa: BLE001 — manutenção nunca derruba o bot
                    self.log(f"manutenção: {type(e).__name__}: {e}")
            time.sleep(5)

    def run(self) -> None:
        from . import romm_queue
        romm_queue.start(self.paths)
        offset = self.cfg.get("offset", 0)
        self.log("bot iniciado")
        import threading
        threading.Thread(target=self._laco_manutencao, name="manutencao", daemon=True).start()
        while True:
            try:
                ups = self.call("getUpdates", offset=offset, timeout=2 if (self.searches or self.buscas or self.descobertas or self.ports_pedidos) else 25,
                                allowed_updates='["message","callback_query"]')
            except Exception as e:  # noqa: BLE001 — sem rede: espera e tenta de novo
                self.log(f"rede: {type(e).__name__}"); time.sleep(30); continue
            for u in ups:
                offset = u["update_id"] + 1
                if u.get("callback_query"):
                    try:
                        with self.trava:
                            self.handle_callback(u["callback_query"])
                    except Exception as e:  # noqa: BLE001
                        self.log(f"erro no botão: {e}")
                    continue
                m = u.get("message") or {}
                if "from" not in m:
                    continue
                try:
                    with self.trava:
                        reply = self.handle_message(m)
                except Exception as e:  # noqa: BLE001
                    self.log(f"erro: {e}"); reply = f"❌ erro interno: {e}"
                if reply:
                    try:
                        self.send(m["chat"]["id"], reply)
                    except Exception as e:  # noqa: BLE001
                        self.log(f"falha ao responder: {e}")
            with self.trava:
                try:
                    self.notify_searches()
                    self.notify_buscas()
                    self.notify_descobertas()
                    self.notify_ports()
                    self.notify_ports_atualizados()
                    self.notify_dispositivos()
                except Exception as e:  # noqa: BLE001
                    self.log(f"entrega de busca: {type(e).__name__}")
            with self.trava:
                self.cfg["offset"] = offset; self.save_cfg()


PAIR_TTL = 30 * 60   # o código de pareamento vale 30 minutos
PAIR_MAX_FAILS = 5   # 5 códigos errados (de qualquer pessoa) e ele deixa de valer: gere outro no Deck


def pair_code(paths: Paths) -> str:
    code = f"{pysecrets.randbelow(10**6):06d}"
    paths.state.mkdir(parents=True, exist_ok=True)
    (paths.state / "telegram-pairing").write_text(code, "utf-8")
    (paths.state / "telegram-pairing.fails").unlink(missing_ok=True)
    return code


def pairing_code_valid(paths: Paths) -> str | None:
    """Código de pareamento em vigor, ou None (não existe, venceu ou errou demais). Sem isso, qualquer pessoa
    que achasse o bot podia tentar os 1 milhão de códigos sem limite."""
    f = paths.state / "telegram-pairing"
    try:
        if time.time() - f.stat().st_mtime > PAIR_TTL:
            f.unlink(missing_ok=True)
            return None
        return f.read_text().strip() or None
    except OSError:
        return None


def pairing_failed(paths: Paths) -> None:
    fails_p = paths.state / "telegram-pairing.fails"
    try:
        n = int(fails_p.read_text()) + 1
    except (OSError, ValueError):
        n = 1
    if n >= PAIR_MAX_FAILS:
        (paths.state / "telegram-pairing").unlink(missing_ok=True)
        fails_p.unlink(missing_ok=True)
    else:
        fails_p.write_text(str(n))


def main() -> None:
    paths = get_paths().ensure()
    tok = (paths.secrets / "telegram")
    if not tok.exists():
        raise SystemExit("sem token: rode  python3 -m dc secret telegram")
    Bot(paths, tok.read_text().strip()).run()
