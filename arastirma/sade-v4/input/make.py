"""Require the B input to equal the original proxy. No new image reads."""
from pathlib import Path
import sys
out=Path(sys.argv[1]).resolve()
if out.is_relative_to(Path.cwd().resolve()): raise ValueError()
def once(src,old,new):
    if src.count(old)!=1: raise ValueError(old)
    return src.replace(old,new)
src=(out/'E.comp').read_text()
for name,gate in [('H','some == 0.0'),('I','area == 0.0 && used == 0.0')]:
    code=once(src,'pc.slot == 1u && pc.strength_delta < 0.0 && g_new == 0.0 && slow',
        '''pc.slot == 1u && pc.strength_delta == -1.0 && g_new == 0.0 && slow &&
        pc.styles == 0u && pc.inten.x == 1.0 && pc.inten.y == 1.0 &&
        all(equal(g_into,here)) && '''+gate)
    code=once(code,'''        const float missing = float(some == 0.0);
        share = mix(share, fresh, missing * (-pc.strength_delta));''','''        share = fresh;''')
    (out/(name+'.comp')).write_text(code)
s=(out/'lab.inc').read_text()
s=once(s,'            p[k]=uint8_t(rgb[k]);','''            if(kind>=24) {
                int value=kind<26 ? 6+(x*13+y*31+7*k)%21 :
                          kind<28 ? 8+(x*3+y*5+k*63)%244 :
                          kind<30 ? (x/7+y/4)%2*181+23 : 24+(x+11*y+52*k)%178;
                bool spare=(kind>=26 && kind<28 && (x%115<2 || y%127<3)) ||
                           (kind>=28 && kind<30 && (x-232)*(x-232)+(y-131)*(y-131)<29*29) ||
                           (kind>=30 && x>215);
                int glow=kind<26 ? (k==1?241:31) : kind<28 ? (k==0?208:20) : 240;
                rgb[k]=flash&&!spare?(value+glow*9)/10:value;
                const _Float16 zero[2]={0,0};
                std::memcpy(m.mapped+y*m.pitch+4*x,zero,sizeof(zero));
            }
            p[k]=uint8_t(rgb[k]);''')
(out/'lab.inc').write_text(s)
s=Path('arastirma/sade-v4/check/test.cpp').read_text()
s=once(s,'kind<24;','kind<32;')
s=once(s,'(shift?"E":"C")','(shift?"I":"H")')
s=once(s,'"net V3 C E"','"net V3 H I"')
(out/'input.cpp').write_text(s)
p=out/'fast217_fixture.inc'
s=once(p.read_text(),'W = 384, H = 216,','W = 512, H = 288,')
p.write_text(once(s,'W==384 && H==216','W==512 && H==288'))
