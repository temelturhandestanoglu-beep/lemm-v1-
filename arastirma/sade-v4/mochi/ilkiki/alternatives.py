"""Exploratory replay of older one-stream alternatives on the second challenge.
Separate from the frozen guard comparison. Does not change any method or score.
"""
import argparse
from pathlib import Path
import json
import second
import analyze as a
from archive_scores import reduce_row,csv_write


def replay(root,model):
    _,clips=a.check_pair(root/model,6)
    frozen=json.loads((root/(model+'.json')).read_text())
    assert frozen['scene']=='cool-2' and frozen['model']==model
    saved=a.scoring.wall,a.scoring.STRIPE
    a.scoring.wall,a.scoring.STRIPE=second.wall,second.STRIPE
    try:
        planes=[a.sequence(True),a.sequence(False)]
        for p in '123':
            control=[clips['g'+p+s] for s in 'sb']
            for name in ('V3','local2','same_surface','donors','region','region_pair'):
                data=a.measure(name,planes,control,[None,None])
                if name=='V3':
                    assert data==frozen['results'][p]['V3']
                yield reduce_row(model,p,name,data)
    finally:
        a.scoring.wall,a.scoring.STRIPE=saved


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    rows=[row for model in ('small','silver') for row in replay(args.root,model)]
    csv_write(args.out,rows)
