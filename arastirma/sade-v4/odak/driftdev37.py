"""Run the same raw Drift replay checks on the three prespecified 37 additions."""
from pathlib import Path
import sys
import driftdev35 as base
from summary import D,sha,read
from audit26 import save
from ballast37 import NAMES

def report(root):
    key='drift37a'
    d=base.report(root,key)
    base.require(d['live']==['V3',*NAMES[1:]],'37 methods')
    d['source']['driftdev37.py']=sha(D/'driftdev37.py')
    return d

if __name__=='__main__':
    if len(sys.argv)!=2 or not __debug__:raise SystemExit('need verified work directory')
    doc=report(Path(sys.argv[1]).resolve())
    save(D/'evidence/drift37a_review.json',doc)
    for m,z in doc['overall']['methods'].items():print(m,z['means'],z['new'],z['loss_cases'])
