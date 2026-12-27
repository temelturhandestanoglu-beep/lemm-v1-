"""Silver (standard) diagnostic without feeding any depth to the repair."""
from pathlib import Path
import argparse
import numpy as np
import analyze as a
from archive_scores import reduce_row,csv_write
import second
import motion_only


def replay(root,challenge):
    model='silver'
    meta,clips=a.check_pair(root/model,6 if challenge else 14)
    saved=a.scoring.wall,a.scoring.STRIPE
    if challenge:
        a.scoring.wall,a.scoring.STRIPE=second.wall,second.STRIPE
    try:
        planes=[a.sequence(True),a.sequence(False)]
        for p in ('12' if challenge else '123'):
            # g1/g2 don't bind the guide. Only n3 can be used as a no-Z 3.00.
            keys=[('n' if p=='3' else 'g')+p+s for s in 'sb']
            for k in keys:
                if any(row['bound'] or row['used'] for row in meta['blocks'][k]['guide']):
                    raise ValueError('network bound depth')
            control=[clips[k] for k in keys]
            def render(name,inputs,base,_unused):
                raw,flow=inputs[:2]
                if name=='V3_noz':
                    return base,np.zeros(raw.shape[:3],np.uint8)
                if name=='motion_gap_noz':
                    # An availability test for the repair, NOT a fresh V3 network run.
                    flow=flow.copy()
                    flow[3:5]=0
                return motion_only.repair(raw,base,flow)
            for name in ('V3_noz','motion_noz','motion_gap_noz'):
                data=a.measure(name,planes,control,[None,None],method_fn=render)
                yield {'scene':'cool-2' if challenge else 'warm-1',**reduce_row(model,p,name,data)}
    finally:
        a.scoring.wall,a.scoring.STRIPE=saved


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('first',type=Path)
    parser.add_argument('second',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    csv_write(args.out,[*replay(args.first,False),*replay(args.second,True)])
