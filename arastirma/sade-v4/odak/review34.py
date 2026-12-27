"""Apply the unchanged 52-condition reviewer to the moving-surface arms."""
from pathlib import Path
import argparse
import review33
from rudder34 import NAMES
from summary import read,sha,D
from audit26 import save
from matrix26 import require

def report(root,full):
    doc=review33.report(root,full,'rudder34','34a',NAMES[1:])
    doc['sources']['review34.py']=sha(D/'review34.py')
    if full:review33.check(read('rudder34_44'),doc)
    return doc

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--first44',action='store_true')
    opts=p.parse_args()
    out=report(opts.root,not opts.first44)
    save(D/('evidence/rudder34_'+('44' if opts.first44 else 'review')+'.json'),out)
