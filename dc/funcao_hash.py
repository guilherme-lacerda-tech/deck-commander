import hashlib,struct

def _validar(d):
    if not isinstance(d,bytes) or not d or len(d)%4 or len(d)>1048576:raise ValueError('bloco inválido')
def exato(dados):
    _validar(dados);return hashlib.sha256(dados).hexdigest()
def hash_bloco(dados):
    _validar(dados);h=hashlib.sha256()
    for (w,) in struct.iter_unpack('<I',dados):h.update(struct.pack('<I',w&0xfc000000 if w>>26 in (2,3) else w))
    return h.hexdigest()
