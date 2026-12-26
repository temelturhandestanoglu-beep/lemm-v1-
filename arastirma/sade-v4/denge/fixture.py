"""Instrument the prior matched-pixel fixture without changing its existing 18 comparisons."""
from pathlib import Path
import sys
here=Path(__file__).resolve().parent
d=Path(sys.argv[1]).resolve()
assert not d.is_relative_to(Path.cwd().resolve())
s=(here.parent/'isik/after.cpp').read_text()
def one(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
one('void assess(', '#include "reversal.inc"\nvoid assess(')
one('    Measure r;','    Measure r;\n    assessReversal(mask,name,a,b);')
one('void selfCheck(){','void selfCheck(){\n    checkReversal();')
one('"V3","hybrid"','"V3","weave"')
one('"dark","mid","colour"','"dark","mid","colour","flat","tint"')
one('    int grain=', '''    if(surface>=3){
        int v=16+x/32;
        if(surface==3)return {v+2,v+3,v};
        int diff=1+(y/11)%17;
        return {v+diff,v+diff/3,v};
    }
    int grain=''')
one('    if(moving())return {240','    if(moving() && surface>=3)return {30,208,226};\n    if(moving())return {240')
one('for(int s=0;s<3;s++)for(int e=0;e<6;e++)','for(int s=0;s<5;s++)for(int e=0;e<(s>=3?2:6);e++)')
one('ACHECK 18','ACHECK 22')
one('unit<20','unit<24')
one('unit<18?3:unit-17','unit<22?3:unit-21')
one('        else if(power==1)','        else if(unit<22)selectScene(3+(unit-18)/2,unit%2);\n        else if(power==1)')
one('power,front,moving());','power,front,moving() && surface<3);')
one('frames==2400','frames==2880')
one(' frames 18 scenes 2 locked',' frames 22 scenes 2 locked')
(d/'after.cpp').write_text(s)
(d/'reversal.inc').write_bytes((here/'reversal.inc').read_bytes())
