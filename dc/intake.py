"""Local read-only intake of authorized game files; no DRM, dumping hardware or native port."""
from __future__ import annotations
import argparse, contextlib, hashlib, json, os, re, shutil, stat, struct, tempfile, zipfile
from pathlib import Path, PurePosixPath

CHUNK=1024*1024
SECTOR=2048
MAX_ENTRIES=250000
MAX_DIR_BYTES=64*1024*1024
DEFAULT_BYTES=100*1024**3
RESERVED={'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))}
GROUPS={
 'texture': 'dds png jpg jpeg tga bmp tif tiff ktx ktx2 gtf gxt tim tm2 tex',
 'model': 'obj fbx gltf glb dae stl mdl mesh', 'audio':'wav ogg flac mp3 wem at9 vag adx ac3',
 'video':'mp4 webm bik bk2 pss m2v pam psmf', 'animation':'anim anm mot',
 'shader':'spv hlsl glsl vert frag shader', 'material':'mat mtl material',
 'text':'txt json xml csv srt ass po locres', 'archive':'pak pck arc bsa bundle zip 7z rar cpk',
 'executable':'elf self exe dll prx sprx dol xex', 'metadata':'sfo ini cfg',
 'save':'sav srm mcr', 'disc':'iso bin cue chd gcm wbfs', 'package':'pkg nsp xci cia wad vpk',
}
EXT={ext:group for group, values in GROUPS.items() for ext in values.split()}

def safe_name(name):
    if '\\' in name or not name or name.startswith('/') or '\x00' in name:
        raise ValueError(f'unsafe path: {name!r}')
    parts=name.split('/')
    for p in parts:
        if p in ('','.','..') or p[-1:] in ('.',' ') or any(ord(c)<32 or c in '<>:"|?*' for c in p) or p.split('.')[0].upper() in RESERVED:
            raise ValueError(f'unsafe path: {name!r}')
    return '/'.join(parts)

def sha_stream(stream, output=None, maximum=None):
    h=hashlib.sha256(); n=0
    while b:=stream.read(CHUNK):
        n+=len(b)
        if maximum is not None and n>maximum: raise ValueError('size limit exceeded')
        h.update(b)
        if output is not None: output.write(b)
    return h.hexdigest(), n

def identify(name, head):
    ext=PurePosixPath(name).suffix.lower().lstrip('.')
    kind=EXT.get(ext,'unknown'); sig=None; arch=None
    signatures=[(b'\x7fELF','ELF','executable'),(b'\x7fPKG','PKG','package'),(b'\x00PSF','SFO','metadata'),(b'\x89PNG\r\n\x1a\n','PNG','texture'),(b'DDS ','DDS','texture'),(b'\xff\xd8\xff','JPEG','texture'),(b'glTF','GLB','model'),(b'OggS','OGG','audio'),(b'fLaC','FLAC','audio'),(b'PK\x03\x04','ZIP','archive'),(b'XEX2','XEX2','executable'),(b'\x03\x02\x23\x07','SPIR-V','shader')]
    for prefix, label, category in signatures:
        if head.startswith(prefix): sig=label; kind=category; break
    if sig=='ELF' and len(head)>=20 and head[5] in (1,2):
        machine=int.from_bytes(head[18:20], 'little' if head[5]==1 else 'big')
        arch={3:'x86',8:'MIPS',20:'PowerPC',21:'PowerPC64',40:'ARM',62:'x86-64',183:'AArch64'}.get(machine,str(machine))
    if head.startswith(b'RIFF') and head[8:12]==b'WAVE': sig='WAVE'; kind='audio'
    return {'category':kind,'signature':sig,'architecture':arch,'classification':'signature' if sig else ('extension_hint' if kind!='unknown' else 'unknown')}

def parse_sfo(data):
    if len(data)<20 or data[:4]!=b'\x00PSF': raise ValueError('invalid SFO')
    _,_,keys,values,count=struct.unpack_from('<4sIIII',data)
    if count>4096 or not 20+16*count<=keys<=values<=len(data): raise ValueError('invalid SFO table')
    result={}
    for i in range(count):
        k,fmt,size,cap,offset=struct.unpack_from('<HHIII',data,20+16*i)
        start=keys+k; end=data.find(b'\0',start,values)
        if start>=values or end<0 or size>cap or values+offset+size>len(data): raise ValueError('invalid SFO entry')
        key=data[start:end].decode('ascii','replace'); raw=data[values+offset:values+offset+size]
        if fmt==0x0204: result[key]=raw.rstrip(b'\0').decode('utf-8','replace')
        elif fmt==0x0404 and size==4: result[key]=int.from_bytes(raw,'little')
    return result

class LimitedReader:
    def __init__(self,f,n): self.f=f; self.n=n
    def read(self,size=-1):
        size=self.n if size<0 else min(self.n,size); b=self.f.read(size); self.n-=len(b); return b

class Source:
    def __init__(self,path): self.path=Path(path).resolve(strict=True); self.entries=[]; self.z=None; self.kind=None
    def __enter__(self):
        try: return self.load()
        except BaseException: self.__exit__(None,None,None); raise
    def __exit__(self,*args):
        if self.z: self.z.close()
    def add(self,name,size,locator):
        if len(self.entries)>=MAX_ENTRIES: raise ValueError('too many entries')
        self.entries.append((safe_name(name),size,locator))
    def load(self):
        p=self.path
        if p.is_dir():
            self.kind='directory'
            for root,dirs,files in os.walk(p,followlinks=False):
                dirs.sort(); files.sort()
                for d in dirs:
                    q=Path(root)/d
                    if q.is_symlink() or (hasattr(q,'is_junction') and q.is_junction()): raise ValueError('linked directory: '+str(q))
                for f in files:
                    q=Path(root)/f
                    if q.is_symlink() or not stat.S_ISREG(q.stat().st_mode): raise ValueError('nonregular file: '+str(q))
                    self.add(q.relative_to(p).as_posix(),q.stat().st_size,q)
        elif p.is_file() and zipfile.is_zipfile(p):
            self.kind='zip'; self.z=zipfile.ZipFile(p)
            for info in self.z.infolist():
                if info.is_dir(): continue
                mode=(info.external_attr>>16)&0xffff
                if stat.S_IFMT(mode) not in (0,stat.S_IFREG) or info.flag_bits&1: raise ValueError('special or encrypted ZIP entry')
                self.add(info.filename,info.file_size,info)
        elif p.is_file():
            with p.open('rb') as f:
                f.seek(16*SECTOR); sig=f.read(7)
            if sig[1:6]==b'CD001': self.kind='iso9660'; self.load_iso()
            else: self.kind='single_file'; self.add(p.name,p.stat().st_size,p)
        else: raise ValueError('unsupported source')
        # reject case-insensitive aliases and file/directory collisions, on all OS
        files=set(); dirs=set()
        for name,_,_ in self.entries:
            key=name.casefold(); parents=[x.as_posix().casefold() for x in PurePosixPath(name).parents if x.as_posix()!='.']
            if key in files or key in dirs or any(parent in files for parent in parents): raise ValueError('path collision: '+name)
            files.add(key); dirs.update(parents)
        self.entries.sort(key=lambda e:e[0]); return self
    def load_iso(self):
        # ISO9660 primary volume only, 2048-byte sectors, no UDF/Rock Ridge/Joliet/multi-extent.
        length=self.path.stat().st_size
        with self.path.open('rb') as f:
            def both(data,off):
                a,b=struct.unpack_from('<I',data,off)[0],struct.unpack_from('>I',data,off+4)[0]
                if a!=b: raise ValueError('ISO endian mismatch')
                return a
            def record(rec):
                if len(rec)<34 or 33+rec[32]>len(rec): raise ValueError('invalid ISO record')
                if rec[1] or rec[26] or rec[27] or rec[25]&128: raise ValueError('extended/interleaved/multi-extent ISO unsupported')
                off=both(rec,2)*SECTOR; size=both(rec,10)
                if off+size>length: raise ValueError('ISO extent out of bounds')
                return off,size,rec[25],rec[33:33+rec[32]]
            pvd=None
            for sector in range(16,80):
                f.seek(sector*SECTOR); block=f.read(SECTOR)
                if len(block)!=SECTOR or block[1:6]!=b'CD001' or block[6]!=1: break
                if block[0]==1: pvd=block; break
                if block[0]==255: break
            if pvd is None or pvd[128:132]!=b'\x00\x08\x08\x00': raise ValueError('unsupported ISO primary volume')
            root=record(pvd[156:156+pvd[156]]); stack=[('',root)]; visited=set()
            dir_total=0
            while stack:
                prefix,(off,size,flags,_) = stack.pop()
                if (off,size) in visited: raise ValueError('repeated ISO directory')
                visited.add((off,size)); dir_total+=size
                if dir_total>MAX_DIR_BYTES or len(visited)>MAX_ENTRIES: raise ValueError('ISO directory budget exceeded')
                f.seek(off); data=f.read(size); i=0
                while i<len(data):
                    n=data[i]
                    if not n: i=(i//SECTOR+1)*SECTOR; continue
                    if i+n>len(data) or i%SECTOR+n>SECTOR: raise ValueError('truncated ISO directory record')
                    rec=record(data[i:i+n]); i+=n
                    if rec[3] in (b'\x00',b'\x01'): continue
                    name=rec[3].decode('ascii','strict').split(';')[0].rstrip('.')
                    if '/' in name: raise ValueError('invalid ISO name')
                    full=safe_name(prefix+name)
                    if rec[2]&2:
                        if full.count('/')>64: raise ValueError('ISO path too deep')
                        stack.append((full+'/',rec))
                    else: self.add(full,rec[1],rec[0])
    @contextlib.contextmanager
    def open(self,locator,size):
        if self.kind=='zip':
            with self.z.open(locator) as f: yield f
        elif self.kind=='iso9660':
            with self.path.open('rb') as f:
                f.seek(locator); yield LimitedReader(f,size)
        else:
            if locator.is_symlink() or not locator.is_file(): raise ValueError('source changed')
            with locator.open('rb') as f: yield f

def classify_platform(records,metadata):
    paths={r['path'].lower() for r in records}; evidence=[]
    for item in metadata:
        tid=str(item['values'].get('TITLE_ID','')).upper()
        if re.fullmatch(r'CUSA\d{5}',tid): evidence.append(('PS4',f'SFO TITLE_ID {tid}'))
        elif re.fullmatch(r'PPSA\d{5}',tid): evidence.append(('PS5',f'SFO TITLE_ID {tid}'))
        elif re.fullmatch(r'PC[SA][A-Z]\d{5}',tid): evidence.append(('PS Vita',f'SFO TITLE_ID {tid}'))
        elif re.fullmatch(r'(BL|BC|NP)[A-Z]{2}\d{5}',tid): evidence.append(('PS3',f'SFO TITLE_ID {tid}'))
        elif re.fullmatch(r'U[CL][A-Z]{2}\d{5}',tid): evidence.append(('PSP',f'SFO TITLE_ID {tid}'))
    if any(p=='system.cnf' for p in paths): evidence.append(('PS1/PS2','SYSTEM.CNF (ambiguous)'))
    if any(p.endswith('ps3_game/param.sfo') for p in paths): evidence.append(('PS3','PS3_GAME/PARAM.SFO'))
    if any(p.endswith('psp_game/param.sfo') for p in paths): evidence.append(('PSP','PSP_GAME/PARAM.SFO'))
    if any(p.endswith('.xex') for p in paths): evidence.append(('Xbox 360','XEX filename hint'))
    if any(p.endswith('default.xbe') for p in paths): evidence.append(('Xbox','default.xbe filename hint'))
    candidates=sorted({x[0] for x in evidence}); return {'candidates':candidates,'evidence':[{'platform':p,'reason':r} for p,r in evidence],'status':'hint_only' if candidates else 'unknown'}

def process(source, destination=None, *, max_bytes=DEFAULT_BYTES, hash_files=True):
    """Inventory or copy to a NEW isolated directory. Originals are never modified."""
    if max_bytes<0: raise ValueError('negative budget')
    dest=Path(destination).resolve() if destination is not None else None
    stage=None
    try:
        with Source(source) as s:
            if dest is not None:
                if dest.exists() or dest.is_symlink(): raise FileExistsError(dest)
                if s.path.is_dir() and dest.is_relative_to(s.path): raise ValueError('destination inside source')
            total=sum(x[1] for x in s.entries)
            if total>max_bytes: raise ValueError(f'input exceeds byte budget: {total}')
            if dest is not None:
                dest.parent.mkdir(parents=True,exist_ok=True)
                if shutil.disk_usage(dest.parent).free<total+16*1024**2: raise ValueError('insufficient free space')
                stage=Path(tempfile.mkdtemp(prefix='.commander-intake-',dir=dest.parent)); (stage/'files').mkdir()
            records=[]; metadata=[]
            for name,size,locator in s.entries:
                with s.open(locator,size) as f: head=f.read(min(size,4096))
                if len(head)!=min(size,4096): raise ValueError('short read: '+name)
                record={'path':name,'bytes':size,**identify(name,head)}
                if record['signature']=='SFO' and size<=1024**2:
                    with s.open(locator,size) as f: raw=f.read(size)
                    try: metadata.append({'path':name,'values':parse_sfo(raw)})
                    except ValueError as e: record['metadata_error']=str(e)
                if hash_files or stage:
                    with s.open(locator,size) as f:
                        if stage:
                            target=stage/'files'/name; target.parent.mkdir(parents=True,exist_ok=True)
                            with target.open('xb') as out: digest,n=sha_stream(f,out,size)
                        else: digest,n=sha_stream(f,maximum=size)
                    if n!=size: raise ValueError('source size changed: '+name)
                    record['sha256']=digest
                records.append(record)
            counts={}
            for r in records: counts[r['category']]=counts.get(r['category'],0)+1
            result={'schema':1,'source':str(s.path),'container':s.kind,'operation':'copy' if stage else 'inventory','file_count':len(records),'total_bytes':total,'categories':counts,'platform':classify_platform(records,metadata),'metadata':metadata,'files':records,'limitations':['Classification is a hint, not decoded assets or verified platform support.','Opaque packages and raw images remain opaque; no decryption or DRM bypass.','ISO9660 primary volume only.']}
            if stage:
                (stage/'manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
                if dest.exists(): raise FileExistsError(dest)
                stage.rename(dest); stage=None
            return result
    finally:
        if stage: shutil.rmtree(stage,ignore_errors=True)

def batch(plan):
    """Execute independent local jobs, continue on failure. Existing outputs not overwritten."""
    rows=[]
    for i,job in enumerate(plan):
        try:
            r=process(job['source'],job.get('destination'),max_bytes=job.get('max_bytes',DEFAULT_BYTES),hash_files=job.get('hash_files',True))
            rows.append({'job':i,'status':'ok','source':job['source'],'file_count':r['file_count'],'categories':r['categories'],'platform':r['platform'],'destination':job.get('destination')})
        except Exception as e: rows.append({'job':i,'status':'failed','error':f'{type(e).__name__}: {e}'})
    return rows

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    for name in ('inspect','import'):
        q=sub.add_parser(name); q.add_argument('source'); q.add_argument('--max-bytes',type=int,default=DEFAULT_BYTES); q.add_argument('--no-hash',action='store_true')
        if name=='import': q.add_argument('destination')
    q=sub.add_parser('batch'); q.add_argument('plan')
    a=p.parse_args(argv)
    try:
        if a.cmd=='batch':
            result=batch(json.loads(Path(a.plan).read_text(encoding='utf-8-sig'))); code=int(any(r['status']!='ok' for r in result))
        else: result=process(a.source,getattr(a,'destination',None),max_bytes=a.max_bytes,hash_files=not a.no_hash); code=0
        print(json.dumps(result,ensure_ascii=True,indent=2)); return code
    except Exception as e:
        print(json.dumps({'error':f'{type(e).__name__}: {e}'},ensure_ascii=True)); return 1

if __name__=='__main__': raise SystemExit(main())


def inventariar_stfs(fonte) -> dict:
    """Inventaria somente a árvore pública de um contêiner STFS/LIVE."""
    from .stfs_multibloco import listar

    entradas = listar(fonte)
    arquivos = [entrada for entrada in entradas if not entrada["diretorio"]]
    return {
        "formato": "stfs",
        "entradas": entradas,
        "total_arquivos_bytes": sum(entrada["tamanho"] for entrada in arquivos),
        "quantidade_arquivos": len(arquivos),
    }


# Resumo de entradas por tipo (Empresa Virtual, PLAN-INT-ACERVO-CARGA-ESTATICA C3-C5). Restaurado junto do intake
# universal em 12/12: a versão da IA tinha apagado process/parse_sfo/batch e quebrado tests/test_intake.py.
def resumir_entradas(entradas):
    grupos = {
        'texturas': {'entradas': 0, 'bytes': 0},
        'audio': {'entradas': 0, 'bytes': 0},
        'video': {'entradas': 0, 'bytes': 0},
        'malhas': {'entradas': 0, 'bytes': 0},
        'desconhecido': {'entradas': 0, 'bytes': 0},
        'cifrado': {'entradas': 0, 'bytes': 0}
    }
    total_entradas = 0
    total_bytes = 0

    for entrada in entradas:
        nome = entrada['nome'].lower()
        tamanho = entrada['tamanho']
        cifrado = entrada.get('cifrada', False)

        if not isinstance(tamanho, int) or tamanho < 0:
            raise ValueError("Tamanho deve ser um número não negativo")

        if cifrado:
            grupos['cifrado']['entradas'] += 1
            grupos['cifrado']['bytes'] += tamanho
        elif nome.endswith(('.dds', '.png', '.jpg', '.jpeg', '.tga', '.bmp', '.tif', '.tiff', '.ktx', '.ktx2', '.gtf', '.gxt', '.tim', '.tm2', '.tex')):
            grupos['texturas']['entradas'] += 1
            grupos['texturas']['bytes'] += tamanho
        elif nome.endswith(('.wav', '.ogg', '.flac', '.mp3', '.wem', '.at9', '.vag', '.adx', '.ac3')):
            grupos['audio']['entradas'] += 1
            grupos['audio']['bytes'] += tamanho
        elif nome.endswith(('.mp4', '.webm', '.bik', '.bk2', '.pss', '.m2v', '.pam', '.psmf')):
            grupos['video']['entradas'] += 1
            grupos['video']['bytes'] += tamanho
        elif nome.endswith(('.obj', '.fbx', '.gltf', '.glb', '.dae', '.stl', '.mdl', '.mesh')):
            grupos['malhas']['entradas'] += 1
            grupos['malhas']['bytes'] += tamanho
        else:
            grupos['desconhecido']['entradas'] += 1
            grupos['desconhecido']['bytes'] += tamanho

        total_entradas += 1
        total_bytes += tamanho

    return {
        'total_entradas': total_entradas,
        'total_bytes': total_bytes,
        'grupos': grupos,
        'certificado': False,
        'metodo': 'Não mede VRAM/FPS'
    }
