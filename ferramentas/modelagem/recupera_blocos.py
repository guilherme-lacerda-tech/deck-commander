# Recupera os blocos originais do Kratos no disco: casa os 16 primeiros bytes e confere o hash FNV do motor.
import mmap, os, struct, sys
iso, modelo, saida = sys.argv[1:4]
os.makedirs(saida, exist_ok=True)
def fnv(b):
    h = 0xcbf29ce484222325
    for (w,) in struct.iter_unpack('<Q', b):
        h = ((h ^ w) * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
    return h
m = mmap.mmap(os.open(iso, os.O_RDONLY), 0, prot=mmap.PROT_READ)
ok = falta = 0
for f in sorted(os.listdir(modelo)):
    if not f.endswith('.bin'):
        continue
    t = open(os.path.join(modelo, f), 'rb').read()
    alvo, p = int(f[:-4], 16), 0
    while True:
        p = m.find(t[:16], p)
        if p < 0:
            falta += 1; print('falta', f); break
        b = m[p:p + len(t)]
        if fnv(b) == alvo:
            open(os.path.join(saida, f), 'wb').write(b); ok += 1; break
        p += 16
open(os.path.join(saida, 'h.txt'), 'w').write('\n'.join(x[:-4] for x in os.listdir(saida) if x.endswith('.bin')))
print('ok', ok, 'falta', falta)
