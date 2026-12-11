"""Cria e valida snapshot antes de substituir arquivos; guarda ZIP anterior."""
from __future__ import annotations
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from tools import gerar_handoff_claude_local as gen

def main():
    destination, archive = gen.DEST, gen.ARCHIVE
    if not destination.is_dir() or not archive.is_file():
        raise RuntimeError('snapshot atual ausente')
    lines=(destination/'MANIFESTO_SHA256.txt').read_text(encoding='utf8').splitlines()
    names={line[66:] for line in lines} | {'MANIFESTO_SHA256.txt'}
    if names != {p.name for p in destination.iterdir()}:
        raise RuntimeError('arquivos do snapshot anterior divergentes')
    for line in lines:
        path=destination/line[66:]
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=line[:64]:
            raise RuntimeError('manifesto anterior divergente: '+path.name)
    with zipfile.ZipFile(archive) as old:
        if old.testzip() is not None or set(old.namelist())!=names:
            raise RuntimeError('ZIP anterior inválido')
    with tempfile.TemporaryDirectory(prefix='dc-handoff-',dir=str(destination.parent)) as folder:
        temp=Path(folder)
        gen.DEST=temp/'snapshot'; gen.ARCHIVE=temp/'snapshot.zip'
        saved=sys.argv; sys.argv=[saved[0]]
        try: gen.main()
        finally: sys.argv=saved
        new_lines=(gen.DEST/'MANIFESTO_SHA256.txt').read_text(encoding='utf8').splitlines()
        for line in new_lines:
            if hashlib.sha256((gen.DEST/line[66:]).read_bytes()).hexdigest()!=line[:64]:
                raise RuntimeError('novo manifesto divergente')
        with zipfile.ZipFile(gen.ARCHIVE) as new:
            if new.testzip() is not None or set(new.namelist())!={p.name for p in gen.DEST.iterdir()}:
                raise RuntimeError('novo ZIP inválido')
        backup=archive.with_name(archive.stem+'.anterior-'+str(time.time_ns())+'.zip')
        with archive.open('rb') as source, backup.open('xb') as target:
            shutil.copyfileobj(source,target,1024*1024)
        if hashlib.sha256(backup.read_bytes()).digest()!=hashlib.sha256(archive.read_bytes()).digest():
            raise RuntimeError('cópia anterior divergente')
        for src in gen.DEST.iterdir(): os.replace(src,destination/src.name)
        os.replace(gen.ARCHIVE,archive)
    print(json.dumps({'zip':str(archive),'bytes':archive.stat().st_size,
        'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'backup':str(backup)},ensure_ascii=False))
if __name__=='__main__': main()
