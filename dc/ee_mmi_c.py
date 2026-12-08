def emitir(op):
    if op not in ('PADDB','PADDH','PADDW','PSUBB','PSUBH','PSUBW'):raise ValueError('op inválida')
    w={'B':1,'H':2,'W':4}[op[-1]];sign='+' if op.startswith('PADD') else '-'
    return f'''#include <stdint.h>
void mmi(const uint8_t *a,const uint8_t *b,uint8_t *out) {{
  for (unsigned i=0;i<16;i+={w}) {{
    uint32_t x=0,y=0;
    for(unsigned j=0;j<{w};j++) {{x|=(uint32_t)a[i+j]<<(8*j);y|=(uint32_t)b[i+j]<<(8*j);}}
    uint32_t z=x {sign} y;
    for(unsigned j=0;j<{w};j++) out[i+j]=(uint8_t)(z>>(8*j));
  }}
}}
'''
