"""Fixed F and G. Reuse only the fixtures, never modify a production shader."""
from pathlib import Path
import sys
out=Path(sys.argv[1]).resolve()
if out.is_relative_to(Path.cwd().resolve()): raise ValueError('temporary directory required')
def once(s,a,b):
    if s.count(a)!=1: raise RuntimeError(a)
    return s.replace(a,b)
d=(out/'D.comp').read_text()
for label,amount in [('F','middle'),('G','middle * smoothstep(2.0/255.0,8.0/255.0,min(abs(fresh.r),min(abs(fresh.g),abs(fresh.b))))')]:
    new='''        const float current = dot(here, vec3(.2126,.7152,.0722));
        const float middle = smoothstep(0.08,0.25,current) * (1.0-smoothstep(0.78,0.98,current));
        share += fresh * (0.20 * '''+amount+''' * missing * smoothstep(-1.0,0.0,pc.strength_delta));'''
    old='        share += fresh * (0.20 * missing * smoothstep(-1.0,0.0,pc.strength_delta));'
    assert not any(w in new for w in ('image','texel','texture','barrier','atomic','return','st_meta'))
    (out/(label+'.comp')).write_text(once(d,old,new))
s=(out/'test.cpp').read_text()
s=(out/'lab.inc').read_text()+'int main('+s.split('int main(')[1]
s=once(s,'kind=0;kind<16;kind++','kind=4;kind<32;kind++')
s=once(s,'if(kind>=16) {','if(kind>=16 && kind<24) {')
s=once(s,'            p[k]=uint8_t(rgb[k]);','''            if(kind>=24) {
                int u=x*116/int(W), l=kind<26 ? 2+u : kind<28 ? 128+u : kind<30 ? 26+(x*7+y*17)%49 : 42+u;
                int value=kind>=28 ? (k==0?l+28:k==1?l:l-25) : l;
                bool active=kind<30 || x<int(W)/2;
                int shine=kind<26 ? (k==2?253:120) : kind<28 ? 18 : kind<30 ? 181 : (k==0?15:192);
                rgb[k]=flash&&active?(value+5*shine)/6:value;
            }
            p[k]=uint8_t(rgb[k]);''')
s=once(s,'if((id==0 && power>=2) || (id==1 && power==1))','if(power==1)')
s=s.replace('(id?"D":"C")','(id?"G":"F")')
s=once(s,'"net V3 C D"','"net V3 F G"')
# Treat only untouched subregions as controls. Count motion over all pixels separately through delta.
s=s.replace('kind>=12 && x>int(W)*3/4+5','((kind>=12 && kind<16) || kind>=30) && x>int(W)*3/4+5')
(out/'test.cpp').write_text(s)
