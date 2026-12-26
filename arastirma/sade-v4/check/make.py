"""Add independent moving, coloured & high-contrast stimuli for C validation."""
from pathlib import Path
import sys
out=Path(sys.argv[1]).resolve()
if out.is_relative_to(Path.cwd().resolve()):raise ValueError('temporary folder required')
c=(out/'C.comp').read_text()
key='1.0 - smoothstep(0.0,0.10,some)'
if c.count(key)!=1: raise ValueError('expected C')
(out/'E.comp').write_text(c.replace(key,'float(some == 0.0)'))
s=(out/'test.cpp').read_text().split('int main(')[0]
key='            p[k]=uint8_t(rgb[k]);'
if s.count(key)!=1: raise ValueError('expected colour output')
s=s.replace(key,'''            if(kind>=16) {
                bool card=kind<18, check=kind>=18 && kind<20, lamp=kind>=20 && kind<22;
                int orig=card ? (x/12+7*(y/9)+k*91)%240+8 :
                         check ? ((x/3+y/4)%2?227:18) :
                         lamp ? 7+((x*21+y*43+k*27)%220) : 30+((x+11*t+7*y+k*13)%176);
                int hot=card ? (k==0?249:17) : check ? 132 : lamp ? (k==1?18:232) : 244;
                bool stay=(lamp && x>100 && x<157 && y>70 && y<120) ||
                          (kind>=22 && (x<50 || x>310));
                rgb[k]=flash&&!stay?(orig+7*hot)/8:orig;
                if(kind>=22 && i>0){
                    const _Float16 move[2] = {11,0};
                    std::memcpy(m.mapped+y*m.pitch+4*x,move,sizeof(move));
                }
            }
            p[k]=uint8_t(rgb[k]);''')
(out/'lab.inc').write_text(s)
