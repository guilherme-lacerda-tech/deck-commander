"""Leitura conservadora de áudio PS-ADPCM do God of War para WAV.

Implementa o VAGp (mono) e o VPK de God of War. O cabeçalho VPK é baseado
no parser de referência do vgmstream: https://github.com/vgmstream/vgmstream/
blob/master/src/meta/vpk.c . As funções só recebem bytes ou leem a origem;
nenhuma altera os recursos do disco.
"""
from __future__ import annotations

import struct
import wave
from pathlib import Path

_COEFICIENTES = ((0, 0), (60, 0), (115, -52), (98, -55), (122, -60))


def _limitar(amostra: int) -> int:
    return max(-32768, min(32767, amostra))


def _nibble_assinado(valor: int) -> int:
    return valor - 16 if valor >= 8 else valor


def decodificar_ps_adpcm(dados: bytes) -> tuple[int, ...]:
    """Decodifica quadros Sony PS-ADPCM de 16 bytes em amostras PCM16 mono."""
    if len(dados) % 16:
        raise ValueError("PS-ADPCM exige blocos de 16 bytes")
    historico_1 = historico_2 = 0
    pcm: list[int] = []
    for inicio in range(0, len(dados), 16):
        quadro = dados[inicio:inicio + 16]
        filtro, deslocamento, flag = quadro[0] >> 4, quadro[0] & 0x0F, quadro[1] & 0x0F
        if filtro >= len(_COEFICIENTES) or deslocamento > 12:
            raise ValueError("quadro PS-ADPCM inválido")
        if flag == 7:
            break
        coef_1, coef_2 = _COEFICIENTES[filtro]
        for byte in quadro[2:]:
            for valor in (byte & 0x0F, byte >> 4):
                amostra = (_nibble_assinado(valor) << 12) >> deslocamento
                amostra += (coef_1 * historico_1 + coef_2 * historico_2 + 32) >> 6
                amostra = _limitar(amostra)
                historico_2, historico_1 = historico_1, amostra
                pcm.append(amostra)
    return tuple(pcm)


def _audio(amostras: tuple[int, ...], taxa: int, canais: int) -> dict:
    if taxa <= 0 or canais < 1:
        raise ValueError("taxa ou canais de áudio inválidos")
    return {"amostras": amostras, "taxa": taxa, "canais": canais}


def decodificar_vag(dados: bytes) -> dict:
    """Decodifica VAGp mono com cabeçalho Sony de 48 bytes."""
    if len(dados) < 48 or dados[:4] != b"VAGp":
        raise ValueError("VAGp ausente")
    tamanho, taxa = struct.unpack_from(">II", dados, 0x0C)
    fim = 48 + tamanho
    if fim > len(dados):
        raise ValueError("corpo VAGp truncado")
    return _audio(decodificar_ps_adpcm(dados[48:fim]), taxa, 1)


def _canais_intercalados(dados: bytes, inicio: int, tamanho: int, canais: int, bloco: int) -> list[bytes]:
    if tamanho % 16 or bloco <= 0 or bloco % 16:
        raise ValueError("interleave VPK inválido")
    cursor, por_canal = inicio, [bytearray() for _ in range(canais)]
    for deslocamento in range(0, tamanho, bloco):
        atual = min(bloco, tamanho - deslocamento)
        for canal in por_canal:
            if cursor + atual > len(dados):
                raise ValueError("corpo VPK truncado")
            canal.extend(dados[cursor:cursor + atual])
            cursor += atual
    return [bytes(canal) for canal in por_canal]


def decodificar_vpk(dados: bytes) -> dict:
    """Decodifica VPK PS2 intercalado; não pressupõe que seja fala."""
    if len(dados) < 0x800 or dados[:4] != b"VPK ":
        raise ValueError("cabeçalho VPK ausente")
    tamanho, inicio, interleave_dobrado, taxa, canais = struct.unpack_from("<IIIII", dados, 0x04)
    if inicio < 0x20 or inicio >= len(dados) or not 1 <= canais <= 8:
        raise ValueError("campos VPK inválidos")
    canais_pcm = [decodificar_ps_adpcm(canal) for canal in _canais_intercalados(
        dados, inicio, tamanho, canais, interleave_dobrado // 2
    )]
    if len({len(canal) for canal in canais_pcm}) != 1:
        raise ValueError("canais VPK têm durações diferentes")
    amostras = tuple(amostra for quadro in zip(*canais_pcm) for amostra in quadro)
    return _audio(amostras, taxa, canais)


def decodificar_arquivo(origem: Path) -> dict:
    """Lê VAG/VPK e retorna PCM; a origem nunca é escrita."""
    dados = Path(origem).read_bytes()
    sufixo = Path(origem).suffix.casefold()
    if sufixo == ".vag":
        return decodificar_vag(dados)
    if sufixo == ".vpk":
        return decodificar_vpk(dados)
    raise ValueError("extensão de áudio não suportada")


def gravar_wav(audio: dict, destino: Path) -> Path:
    """Escreve um novo WAV explícito; não modifica VAG/VPK de origem."""
    amostras = audio["amostras"]
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(destino), "wb") as arquivo:
        arquivo.setnchannels(audio["canais"])
        arquivo.setsampwidth(2)
        arquivo.setframerate(audio["taxa"])
        arquivo.writeframes(struct.pack("<" + "h" * len(amostras), *amostras))
    return destino


def categoria(nome: str, tamanho: int) -> str:
    """Classifica só quando extensão, nome ou tamanho sustentam a inferência."""
    arquivo, sufixo = Path(nome).stem.upper(), Path(nome).suffix.upper()
    if sufixo == ".VPK":
        return "música"
    if sufixo in {".VA1", ".VA2", ".VA3", ".VA4"} or (arquivo.startswith("P") and len(arquivo) >= 3 and arquivo[1:3].isdigit()):
        return "fala"
    if sufixo == ".VAG" and tamanho <= 16 * 1024:
        return "efeito provável (tamanho)"
    return "não classificado"


def catalogar(entradas: list[dict]) -> dict:
    """Resume os recursos conhecidos, preservando a incerteza de nomes ambíguos."""
    resumo: dict[str, dict[str, int]] = {}
    for entrada in entradas:
        tipo = categoria(entrada["nome"], entrada["tamanho"])
        atual = resumo.setdefault(tipo, {"quantidade": 0, "bytes": 0})
        atual["quantidade"] += 1
        atual["bytes"] += entrada["tamanho"]
    return resumo
