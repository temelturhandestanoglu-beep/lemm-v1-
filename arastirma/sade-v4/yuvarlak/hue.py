"""Independent wall with horizontal hue bands under the same occlusion geometry."""
from pathlib import Path
import sys
D=Path(sys.argv[1])
p=D/'lab.inc'
s=p.read_text()
tag='int rgb[3]={v+2,v+3,v};'
assert s.count(tag)==1
p.write_text(s.replace(tag,tag+'''
        if(hueFixture){
            // Preserve R + 2G + B = 4v + 8. Vary colour, hue direction and amplitude only.
            const int a=1+(y/9)%10, b=(y/11)%3-1;
            rgb[0]=v+2+a; rgb[1]=v+2+b; rgb[2]=v+2-a-2*b;
        }'''))
p=D/'follow.cpp'
s=p.read_text()
def swap(old,new):
    global s
    assert s.count(old)==1,old
    s=s.replace(old,new)
swap('#include "lab.inc"','#include <cstdlib>\nstatic const bool hueFixture=std::getenv("SADE_HUE_TEST")!=nullptr;\n#include "lab.inc"')
swap('if(kind>=4 && hz!=30)continue;', 'if(hueFixture && (intact || kind!=0))continue;\n        if(kind>=4 && hz!=30)continue;')
swap('require(scenes==26 && locked==4 && frames==3600,"coverage");','if(hueFixture)require(scenes==4 && locked==0 && frames==480,"hue coverage");\n    else require(scenes==26 && locked==4 && frames==3600,"coverage");')
p.write_text(s)
