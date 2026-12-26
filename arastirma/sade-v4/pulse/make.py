from pathlib import Path
import sys
out=Path(sys.argv[1]).resolve()
if out.is_relative_to(Path.cwd().resolve()): raise ValueError()
def once(s,a,b):
    if s.count(a)!=1:raise ValueError(a)
    return s.replace(a,b)
s=(out/'test.cpp').read_text().split('int main(')[0]
s=once(s,'void paintLab(Frame& c,','bool settled=false;\nvoid paintLab(Frame& c,')
s=once(s,'object && t>=off-2 && t<off','object && (settled || (t>=off-2 && t<off))')
s=once(s,'            p[k]=uint8_t(rgb[k]);','''            if(kind>=32){
                int v=kind<34 ? 15+(x*7+y*11)%98 : kind<36 ? 85+(x/4+y/9)%2*43 :
                      kind<38 ? 205-(y/10)%3*24 : 19+(x+3*y+17*k)%193;
                int light=kind<34 ? (k==2?15:191) : kind<36 ? (k==2?245:91) :
                          kind<38 ? (k==0?163:30) : (k==1?210:60);
                bool hud=kind>=38 && ((x>97 && x<104) || (y>127 && y<136));
                rgb[k]=flash&&!hud?(v+3*light)/4:v;
            }
            p[k]=uint8_t(rgb[k]);''')
(out/'active.inc').write_text(s)
