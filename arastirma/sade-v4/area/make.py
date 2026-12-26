"""Read only workgroup values already populated by the production shader."""
from pathlib import Path
import sys
out=Path(sys.argv[1]).resolve()
if out.is_relative_to(Path.cwd().resolve()): raise ValueError()
def once(src,old,new):
    if src.count(old)!=1: raise ValueError(old)
    return src.replace(old,new)
src=(out/'I.comp').read_text()
for mark,index in [('J',25),('K',16)]:
    body='''        float any_support = 0.0;
        [[unroll]] for (int k=0;k<9;++k) any_support = max(any_support,s_usable[INDEX+k]);
        if (any_support == 0.0) share=mix(share,fresh,1.0-smoothstep(-1.0,-0.5,pc.strength_delta));'''.replace('INDEX',str(index))
    code=once(src,'pc.slot == 1u && pc.strength_delta == -1.0','pc.slot == 1u && pc.strength_delta < -0.5')
    code=once(code,'        share = fresh;',body)
    (out/(mark+'.comp')).write_text(code)
s=(out/'lab.inc').read_text()
s=once(s,'            p[k]=uint8_t(rgb[k]);','''            if(kind>=32) {
                int base=kind<34 ? 13+(3*x+5*y+k*75)%212 :
                         kind<36 ? 93+((x/9+y/7)%2)*91 :
                         kind<38 ? 20+((x+3*y+k*10)%144) : 8+((3*x+2*y)%202);
                bool stable=(kind<34 && x>=183 && x<193) ||
                            (kind>=34 && kind<36 && (x==217 || y==195)) ||
                            (kind>=36 && kind<38 && x+y<244);
                int bright=k==0 ? 19 : k==1 ? 163 : 220;
                rgb[k]=flash&&!stable ? (base+5*bright)/6 : base;
            }
            p[k]=uint8_t(rgb[k]);''')
(out/'lab.inc').write_text(s)
s=(out/'input.cpp').read_text()
s=once(s,'kind<32;','kind<40;')
s=once(s,'(shift?"I":"H")','(shift?"K":"J")')
s=once(s,'"net V3 H I"','"net V3 J K"')
(out/'area.cpp').write_text(s)
