import hashlib, json, struct, tempfile, unittest, zipfile
from pathlib import Path
from dc.intake import process, parse_sfo, batch, safe_name

def sfo(key='TITLE_ID',val='CUSA12345'):
    k=key.encode()+b'\0'; v=val.encode()+b'\0'
    return struct.pack('<4sIIII',b'\0PSF',0x101,36,36+len(k),1)+struct.pack('<HHIII',0,0x0204,len(v),len(v),0)+k+v

def iso_fixture(path, bad=False):
    S=2048; image=bytearray(24*S)
    def both(n): return struct.pack('<I',n)+struct.pack('>I',n)
    def rec(name,sector,size,flag=0):
        n=33+len(name)+(len(name)%2==0); b=bytearray(n); b[0]=n; b[2:10]=both(sector); b[10:18]=both(size); b[25]=flag; b[28:32]=b'\1\0\0\1'; b[32]=len(name); b[33:33+len(name)]=name; return b
    p=16*S; image[p:p+7]=b'\1CD001\1'; image[p+128:p+132]=b'\0\x08\x08\0'; r=rec(b'\0',20,S,2); image[p+156:p+156+len(r)]=r
    image[17*S:17*S+7]=b'\xffCD001\1'
    root=rec(b'\0',20,S,2)+rec(b'\1',20,S,2)+rec(b'SYSTEM.CNF;1',23 if not bad else 99,4)+rec(b'ASSETS',21,S,2)
    image[20*S:20*S+len(root)]=root
    d=rec(b'\0',21,S,2)+rec(b'\1',20,S,2)+rec(b'TEX.DDS;1',22,8)
    image[21*S:21*S+len(d)]=d; image[22*S:22*S+8]=b'DDS test'; image[23*S:23*S+4]=b'BOOT'; path.write_bytes(image)

class Tests(unittest.TestCase):
    def setUp(self): self.tmp=tempfile.TemporaryDirectory(); self.p=Path(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()
    def make_zip(self, entries):
        p=self.p/'a.zip'
        with zipfile.ZipFile(p,'w') as z:
            for n,b in entries: z.writestr(n,b)
        return p
    def test_ps4_directory(self):
        src=self.p/'game'; (src/'sce_sys').mkdir(parents=True); (src/'sce_sys'/'param.sfo').write_bytes(sfo()); (src/'tex.dds').write_bytes(b'DDS data')
        r=process(src); self.assertEqual(r['platform']['candidates'],['PS4']); self.assertEqual(r['categories']['texture'],1); self.assertEqual(r['files'][1]['sha256'],hashlib.sha256(b'DDS data').hexdigest())
    def test_zip_import(self):
        p=self.make_zip([('dir/tex.dds',b'DDS data'),('misc.txt',b'hi')]); dest=self.p/'out'; r=process(p,dest); self.assertEqual(r['file_count'],2); self.assertEqual((dest/'files/dir/tex.dds').read_bytes(),b'DDS data'); self.assertEqual(json.loads((dest/'manifest.json').read_text())['file_count'],2)
    def test_traversal(self):
        p=self.make_zip([('../bad.txt',b'bad')]); dest=self.p/'out'
        with self.assertRaises(ValueError): process(p,dest)
        self.assertFalse(dest.exists())
    def test_reserved(self):
        for n in ['CON.txt','a/../x','C:/a','a\\b','x.','a//b']:
            with self.subTest(n=n),self.assertRaises(ValueError): safe_name(n)
    def test_collision(self):
        for entries in [[('x',b'a'),('X',b'b')],[('a/b',b'a'),('a',b'b')]]:
            with self.subTest(entries=entries),self.assertRaises(ValueError): process(self.make_zip(entries))
    def test_budget(self):
        p=self.make_zip([('a',b'1234')]); dest=self.p/'out'
        with self.assertRaises(ValueError): process(p,dest,max_bytes=3)
        self.assertFalse(dest.exists())
    def test_no_overwrite(self):
        p=self.make_zip([('a',b'x')]); dest=self.p/'out'; dest.mkdir(); (dest/'keep').write_text('keep')
        with self.assertRaises(FileExistsError): process(p,dest)
        self.assertEqual((dest/'keep').read_text(),'keep')
    def test_no_inside_source(self):
        src=self.p/'game'; src.mkdir(); (src/'a').write_bytes(b'a')
        with self.assertRaises(ValueError): process(src,src/'out')
    def test_iso_nested(self):
        p=self.p/'game.iso'; iso_fixture(p); dest=self.p/'out'; r=process(p,dest)
        self.assertEqual(r['container'],'iso9660'); self.assertEqual(r['file_count'],2); self.assertEqual((dest/'files/ASSETS/TEX.DDS').read_bytes(),b'DDS test'); self.assertEqual((dest/'files/SYSTEM.CNF').read_bytes(),b'BOOT')
    def test_iso_bounds(self):
        p=self.p/'game.iso'; iso_fixture(p,True)
        with self.assertRaises(ValueError): process(p)
    def test_opaque(self):
        p=self.p/'game.pkg'; p.write_bytes(b'\x7fPKG'+b'x'*10); r=process(p); self.assertEqual(r['container'],'single_file'); self.assertEqual(r['files'][0]['signature'],'PKG'); self.assertEqual(r['platform']['status'],'unknown')
    def test_sfo_invalid(self):
        with self.assertRaises(ValueError): parse_sfo(sfo()[:24])
    def test_batch_continues(self):
        p=self.make_zip([('a',b'x')]); rows=batch([{'source':str(self.p/'missing')},{'source':str(p)}]); self.assertEqual([r['status'] for r in rows],['failed','ok'])
    def test_no_hash(self):
        p=self.make_zip([('a',b'x')]); self.assertNotIn('sha256',process(p,hash_files=False)['files'][0])
    def test_zip_symlink(self):
        p=self.p/'link.zip'; info=zipfile.ZipInfo('link'); info.create_system=3; info.external_attr=0o120777<<16
        with zipfile.ZipFile(p,'w') as z:z.writestr(info,'../target')
        with self.assertRaises(ValueError): process(p)
    def test_dir_symlink(self):
        src=self.p/'src'; src.mkdir(); target=self.p/'target'; target.write_bytes(b'a')
        try: (src/'link').symlink_to(target)
        except OSError: self.skipTest('symlinks unavailable')
        with self.assertRaises(ValueError): process(src)
if __name__=='__main__': unittest.main()
