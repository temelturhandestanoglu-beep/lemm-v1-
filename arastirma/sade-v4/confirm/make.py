"""Last, independent larger-size check. Does not change the J program."""
from pathlib import Path
import sys
out=Path(sys.argv[1]).resolve()
if out.is_relative_to(Path.cwd().resolve()): raise ValueError()
def once(src,old,new):
    if src.count(old)!=1: raise ValueError(old)
    return src.replace(old,new)
s=(out/'lab.inc').read_text()
s=once(s,'            p[k]=uint8_t(rgb[k]);','''            if(kind>=40) {
                int base=kind<42 ? 24+(5*x+3*y+24*k)%175 : kind<44 ? 33+(x/4+7*y+k*12)%123 :
                         kind<46 ? 60+(x/6+y/7)%2*80 : 12+(x+2*y+17*t+k*23)%183;
                bool shield=kind<42 ? (x>=315 && x<=325) :
                           kind<44 ? (y>99 && y<106) || (x%255==127) :
                           kind<46 ? (x-323)*(x-323)+(y-123)*(y-123)<40*40 : false;
                int v1=k==2 ? 233:27;
                rgb[k]=flash&&!shield?(base+6*v1)/7:base;
                if(kind>=46 && t>0){
                    const _Float16 mv[2]={17,0};
                    std::memcpy(m.mapped+y*m.pitch+4*x,mv,sizeof(mv));
                }
            }
            p[k]=uint8_t(rgb[k]);''')
(out/'lab.inc').write_text(s)
p=out/'fast217_fixture.inc'
s=once(p.read_text(),'W = 512, H = 288,','W = 640, H = 360,')
p.write_text(once(s,'W==512 && H==288','W==640 && H==360'))
