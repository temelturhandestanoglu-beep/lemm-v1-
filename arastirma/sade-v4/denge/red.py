"""The previous shader must reproduce the dark failure on both network variants."""
from pathlib import Path
import sys
from statistics import mean
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'isik'))
import report
_,_,w,a=report.merged(['texture','late'])
for m in ['V3','weave','lean','repair']:
    rows=[z for k,z in w[m].items() if k[1]==0]
    assert len(rows)==8
    print(m,'ages 1/2/3 and absolute temporal difference',*[round(mean(v[c] for v in rows),6) for c in ('age1','age2','age3','fluct')])
bad=[k for k,v in w['weave'].items() if k[1]==0 and v['fluct']>w['V3'][k]['fluct']]
assert len(bad)==8
if '--require-clean' in sys.argv:assert not bad, bad
