"""Apply the unchanged 52-condition reviewer to the directional crest models."""
from pathlib import Path
import argparse
import review33
from spar36 import NAMES
from summary import read,sha,D
from audit26 import save
from matrix26 import require

def report(root,full):
    doc=review33.report(root,full,'spar36','36a',NAMES[1:],'mast35','35a','mast')
    doc['sources']['review36.py']=sha(D/'review36.py')
    if full:review33.check(read('spar36_44'),doc)
    return doc

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--first44',action='store_true')
    opts=p.parse_args()
    out=report(opts.root,not opts.first44)
    save(D/('evidence/spar36_'+('44' if opts.first44 else 'review')+'.json'),out)
