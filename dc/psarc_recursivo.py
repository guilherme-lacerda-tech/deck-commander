"""Recursive read-only PSARC inventory using published v2 parsers.
Spool only nested archives to a private temporary directory; no extracted games
or archive-controlled filesystem paths. Bounded total decoded bytes and metadata.
"""
import os,struct,tempfile
from pathlib import Path
from dc.psarc_nomes_v2 import catalogar
from dc.psarc_bloco_v2 import decodificar


def _read(f,off,n):
    if not 0<=n<=65536 or off<0:raise ValueError('bloco inválido')
    f.seek(off);b=f.read(n)
    if len(b)!=n:raise ValueError('bloco truncado')
    return b


def inventario(path,*,max_depth=3,max_nested_bytes=512*1024**2,max_total_bytes=2*1024**3,max_entries=50_000,max_toc=8*1024**2,max_block_refs=500_000,max_probe_bytes=512*1024**2,workspace=None):
    if any(type(x)is not int or x<0 for x in (max_depth,max_nested_bytes,max_total_bytes,max_entries,max_toc,max_block_refs,max_probe_bytes)) or not 0<=max_depth<=8 or not 1<=max_entries<=100000 or not 32<=max_toc<=16*1024**2 or not 1<=max_block_refs<=1_000_000 or not 4<=max_probe_bytes<=2*1024**3 or not 0<max_nested_bytes<=max_total_bytes<=8*1024**3:raise ValueError('limites inválidos')
    report=[];skips=[];used=0;entries=0;archives=0;probe_bytes=0;active_refs=0;active_toc=0
    with tempfile.TemporaryDirectory(prefix='dc-psarc-',dir=workspace) as tmp:
        def walk(p,chain,depth):
            nonlocal used,entries,archives,probe_bytes,active_refs,active_toc
            with open(p,'rb') as f:
                h=f.read(32)
                if len(h)!=32:raise ValueError('PSARC truncado')
                magic,ver,comp,toc,stride,count,block,flags=struct.unpack('>4sI4sIIIII',h)
                if magic!=b'PSAR' or ver!=0x10004 or comp!=b'zlib' or flags&~3 or not 1<=count<=max_entries-entries+1 or toc>max_toc or stride!=30 or not 256<=block<=65536 or block&(block-1) or toc<32+30*count:raise ValueError('PSARC não suportado/limite de metadados')
                # Before allocating the existing catalog, cap live block refs and TOC
                # across all recursion levels, not only individual files.
                refs=0
                for _ in range(count):
                    raw=f.read(30)
                    if len(raw)!=30:raise ValueError('TOC truncada')
                    size=int.from_bytes(raw[20:25],'big');refs+=(size+block-1)//block
                    if refs+active_refs>max_block_refs:raise ValueError('limite de referências de blocos em memória')
                if active_toc+toc>max_toc:raise ValueError('limite de TOC em memória')
                active_refs+=refs;active_toc+=toc
                pairs=catalogar(p);archives+=1;entries+=len(pairs)
                if entries>max_entries:raise ValueError('limite global de entradas')
                for pub,e in pairs:
                    name=pub['nome'];route=chain+[name];item={'caminho':route,'profundidade':depth,'tamanho':pub['tamanho'],'tipo':'arquivo'};report.append(item)
                    # Detect nested PSARC by magic, not suffix, without full decode.
                    if not e['blocos'] or pub['tamanho']<4:continue
                    off,physical,logical=e['blocos'][0]
                    if logical>max_probe_bytes-probe_bytes:
                        skips.append({'caminho':route,'motivo':'limite de leitura de prefixos'});continue
                    probe_bytes+=logical;first=decodificar(_read(f,off,physical),logical,pub['compressao'])
                    if first[:4]!=b'PSAR':continue
                    item['tipo']='psarc';size=pub['tamanho']
                    if depth>=max_depth or size>max_nested_bytes or size>max_total_bytes-used:
                        skips.append({'caminho':route,'motivo':'limite de profundidade/bytes'});continue
                    used+=size;sub=Path(tmp)/f'{entries}-{archives}-{len(report)}.psarc'
                    try:
                        with sub.open('xb') as out:
                            out.write(first)
                            for off,physical,logical in e['blocos'][1:]:out.write(decodificar(_read(f,off,physical),logical,pub['compressao']))
                        if sub.stat().st_size!=size:raise ValueError('PSARC aninhado truncado')
                        walk(sub,route,depth+1)
                    finally:sub.unlink(missing_ok=True)
                active_refs-=refs;active_toc-=toc
        walk(Path(path),[],0)
    return {'arquivos':report,'arquivos_contados':entries,'arquivos_psarc':archives,'bytes_aninhados_decodificados':used,'bytes_prefixos_decodificados':probe_bytes,'ignorados':skips,'completo':not skips,'limites':{'profundidade':max_depth,'bytes_aninhados':max_nested_bytes,'bytes_total':max_total_bytes,'entradas':max_entries,'toc_ativa':max_toc,'referencias_blocos_ativas':max_block_refs,'prefixos_total':max_probe_bytes}}
