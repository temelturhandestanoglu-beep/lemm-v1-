"""Separate, predeclared reproduction. Does not replace missing statistical support."""
import json
from pathlib import Path
import numpy as np
from game.proof import rows,load,floats,codes
import installer
import game_deps as g
from resolution import acquire

LEVEL='map-mym/circuit2'


def describe(folder):
    r=json.loads((folder/'measure.json').read_text())
    if r['level']!=LEVEL or r['resolution']!=[2560,1440]:raise ValueError('unexpected case')
    a=rows(folder)
    frames=[]
    for f in r['frames']:
        i=f['frame']-1
        z=a[i]
        if int(z['frame'])!=f['frame']:raise ValueError('trace mismatch')
        cols={k:load(folder,z,k) for k in 'XYZP'}
        extrema={k:[int(y.min()),int(y.max())] for k,y in cols.items()}
        t=np.memmap(folder/(str(f['frame'])+'T.rgba'),mode='r',dtype='u1').reshape(-1,4)[:,:3]
        extrema['T']=[int(t.min()),int(t.max())]
        frames.append(dict(number=i+1,ranges=extrema,diffs=f['rgb8_max'],
                        edge=f.get('edge_n'),tick=int(z['tick']),same_tick=bool(z['tick']==a[i-1]['tick']),
                        previous_play=bool(a[i-1]['play']),post_nonzero=bool(cols['P'].any()),
                        raw=f.get('raw'),live=f.get('trained'),hashes=f['hashes']))
    return dict(level=LEVEL,valid=r['valid'],binary=r['binary'],model=r['model'],counts=r['counts'],frames=frames)


def run(first,out):
    with installer.locked(False):
        installer.audit()
        out.mkdir(exist_ok=False)
        with g.display(g.env(g.ROOT,out/'server'),out/'xvfb',2784,1632) as display:
            acquire(out/'retry',display,LEVEL,2560,1440)
    a,b=describe(first),describe(out/'retry')
    if any(a[k]!=b[k] for k in ('binary','model')):raise ValueError('different candidate')
    with (out/'record.json').open('x') as fp:json.dump(dict(first=a,retry=b),fp,indent=2)
    print('retest',b['valid'])


if __name__=='__main__':
    import sys
    run(g.private(sys.argv[1]),g.private(sys.argv[2]))
