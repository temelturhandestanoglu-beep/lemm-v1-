"""Prior paired failures must still be reproduced before accepting a candidate."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'bkontrol'))
import measure as old
for net in ['base','alt']:
    i,p,r=old.parse('mix',net)
    for group in ['dark','effects']:
        s=old.read_ci.group(r,group)
        v,h=[s['mean'][m]['trail'] for m in ['V3','hybrid']]
        print(net,group,v,h,'worse',s['above_V3']['hybrid']['trail'],s['count'])
        if '--require-clean' in sys.argv:assert h<=v
