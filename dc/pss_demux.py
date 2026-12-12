import os
from dc import pss_indice as indice


def extrair(path, destino):
    if os.path.exists(destino):
        raise FileExistsError("Destino já existe")

    packets = indice.indexar(path)
    stream_tamanhos = {}
    streams = {}

    with open(path, 'rb') as f:
        for p in packets:
            id_ = p['id']
            offset = p['offset']
            tamanho = p['tamanho']

            if id_ == 0xBA:
                continue
            elif id_ == 0xB9:
                break

            f.seek(offset)
            data = f.read(tamanho)

            # PES header is 3 bytes: 0x80, 0x00, 0x00
            # The payload starts after the 3-byte header
            payload = data[3:]
            
            if id_ not in streams:
                streams[id_] = []
                stream_tamanhos[id_] = 0

            streams[id_].append(payload)
            stream_tamanhos[id_] += len(payload)

    os.makedirs(destino, exist_ok=True)

    for id_, dados in streams.items():
        with open(os.path.join(destino, f"{id_:02x}.bin"), 'wb') as f:
            for d in dados:
                f.write(d)

    return {hex(k)[2:].lower(): v for k, v in stream_tamanhos.items()}
