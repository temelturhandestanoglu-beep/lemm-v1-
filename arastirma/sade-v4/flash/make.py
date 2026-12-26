"""Phase-specific hypotheses. Use the lab fixture but keep independent locks and eight new cases."""
from pathlib import Path
import sys
def once(src,a,b):
    if src.count(a)!=1: raise RuntimeError(a)
    return src.replace(a,b)
out=Path(sys.argv[1]).resolve()
if out.is_relative_to(Path.cwd().resolve()): raise ValueError('temporary output required')
src=Path('third_party/mochizuki/windows/shaders/renodx-fast/il.comp').read_text()
end='    return mix(share, old_share, max(still, fits));'
for name, extra in {
    'C': '''    // If B saw an empty neighbourhood at low strength, use its fresh response as A.
    if (pc.slot == 1u && pc.strength_delta < 0.0 && g_new == 0.0 && slow) {
        const float missing = 1.0 - smoothstep(0.0,0.10,some);
        share = mix(share, fresh, missing * (-pc.strength_delta));
    }
''',
    'D': '''    // Halfway from the missing 0.6 share to a full second contribution. Only the display.
    if (pc.strength_delta > -1.0 && g_new == 0.0 && slow) {
        const float missing = 1.0 - smoothstep(0.0,0.10,some);
        share += fresh * (0.20 * missing * smoothstep(-1.0,0.0,pc.strength_delta));
    }
'''
}.items():
    if any(w in extra for w in ('image','texel','texture','atomic','barrier','st_meta','return')): raise ValueError()
    (out/(name+'.comp')).write_text(once(src,end,extra+end))
test=Path('arastirma/sade-v4/lab/test.cpp').read_text()
test=once(test,'kind<8;kind++','kind<16;kind++')
test=once(test,'55+weave+((x*19+y*5)%25);','''kind<8 ? 55+weave+((x*19+y*5)%25) :
                    kind<10 ? 4+((x*3+y*5)%18) :
                    kind<12 ? 149+((x*13+y*31)%82) :
                    kind<14 ? 18+((x/5+y/4)%2)*166 : 10+x*226/int(W);''')
test=once(test,'if(flash) rgb[k]=kind<6 ? (v+3*239)/4 : (v+(k?18:238))/2;', '''if(flash) {
                if(kind<8) rgb[k]=kind<6 ? (v+3*239)/4 : (v+(k?18:238))/2;
                else if(kind<10) rgb[k]=(v+(k==2?220:86))/2;
                else if(kind<12) rgb[k]=v/4;
                else if(kind<14 && x<int(W)*2/3) rgb[k]=(v+3*(k==1?225:40))/4;
                else if(kind>=14 && x<int(W)*3/4) rgb[k]=(v+3*249)/4;
            }''')
test=once(test,'if(power==1 || (id==0 && power==2))','if((id==0 && power>=2) || (id==1 && power==1))')
test=once(test,'(id?"B":"A")','(id?"D":"C")')
test=once(test,'"net V3 A B"','"net V3 C D"')
test=once(test,'if(age>tail)continue;', '''if(age>tail)continue;
            if(kind>=12 && x>int(W)*3/4+5)for(int k=0;k<3;k++)r.control.add(diff(t,j+k));''')
test=once(test,'score(u,bare).print();std::cout<<std::endl;', '''score(u,bare).print();std::cout<<std::endl;
                if(kind>=4){
                    long outside=0,after=0,early=0,empty=changes(wall,bare);
                    for(int t=0;t<int(Length);++t)for(int y=0;y<int(H);++y)for(int x=0;x<int(W);++x)
                    for(int ch=0;ch<3;++ch){
                        int j=(y*int(W)+x)*3+ch;
                        if(u.rgb[t][j]==v.rgb[t][j])continue;
                        early+=t<effectOff(kind);
                        after+=t>=effectOff(kind)+1;
                        outside+=kind>=12 && x>int(W)*3/4+5;
                    }
                    std::cout<<"EXTRA "<<kind<<' '<<power<<' '<<(id?"D":"C")<<' '<<early<<' '<<after<<' '<<outside<<' '<<empty<<std::endl;
                }''')
(out/'test.cpp').write_text(test)
