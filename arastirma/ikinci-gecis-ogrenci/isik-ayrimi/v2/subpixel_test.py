"""Motion-only development. Compare against frozen V2 counts on the same inputs."""
import csv
import sys
from collections import defaultdict
from pathlib import Path
import cv2
import numpy as np
from subpixel import recover
from inputs import vector
from unseen import KEYS,scene
from stress import _zoom, _resample
from holdout import KEYS as OLD, scene as legacy


def cases():
    for k in KEYS:
        for kind in ('obj', 'empty'):
            c = scene(k, empty=kind=='empty')
            for case in ('exact','noise','half'):
                yield k,kind,case,c['x'],vector(c,k,case),c['exposed'],c['fast']
    for k in OLD:
        x,mv = _zoom(legacy(k, empty=True)['x'][0])
        zero = np.zeros(x.shape[:3],bool)
        yield k,'empty','zoom',x,mv,zero,zero
        yield k,'empty','zoom_blocks32',x,_resample(mv,32,cv2.INTER_NEAREST),zero,zero


def main():
    cv2.setNumThreads(1)
    base = Path(__file__).resolve().parent
    ref = {}
    with (base/'test_motion.csv').open() as f:
        for r in csv.DictReader(f):
            if r['method']=='V2' and r['scene']!='all':
                ref[int(r['scene']),r['kind'],r['motion']] = tuple(int(r[i]) for i in ('tp','fp','light_fp'))
    with (base/'motion_stress.csv').open() as f:
        for r in csv.DictReader(f):
            if r['case'].startswith('zoom') and r['scene']!='all':
                ref[int(r['scene']),'empty',r['case']] = tuple(int(r[i]) for i in ('tp','fp','light_fp'))
    writer = csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['scene','kind','motion','method','pixels','true','tp','fp','lights','light_fp','precision','recall','fpr'])
    total = defaultdict(lambda:np.zeros(6,'i8'))
    def emit(k,g,v):
        n,p,tp,fp,_,_ = map(int,v)
        writer.writerow([k,*g,*v,tp/(tp+fp) if tp+fp else '',tp/p if p else '',fp/(n-p)])
    for k,kind,case,x,mv,a,b in cases():
        hit,m = recover(x,mv)
        assert hit.shape==a.shape and hit.dtype==bool
        assert m.shape==mv.shape and m.dtype==np.float32 and np.isfinite(m).all()
        q,a,b = hit[3:],a[3:],b[3:]
        for name,(tp,fp,lit) in [('V2',ref[k,kind,case]),
                                 ('Recover',((q&a).sum(),(q&~a).sum(),(q&b).sum()))]:
            g=(kind,case,name)
            values=np.array([q.size,a.sum(),tp,fp,b.sum(),lit])
            total[g]+=values
            emit(k,g,values)
    for g,v in total.items():
        emit('all',g,v)

if __name__=='__main__':
    main()
